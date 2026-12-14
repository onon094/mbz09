#!/usr/bin/env python3
"""Gitee WebHook 接收器：校验签名后异步触发 ECS 上的部署脚本。

监听 0.0.0.0:9000（只应通过 Nginx /hooks/gitee 暴露，安全组不要开放 9000）。
配置来自 systemd EnvironmentFile：
  GITEE_WEBHOOK_SECRET   必填，WebHook 签名密钥或密码
  GITEE_REPO_FULL_NAME   仓库全名，默认 reki_z_z/mbz_0923
  WEBHOOK_PORT           监听端口，默认 9000
  WEBHOOK_DEPLOY_SCRIPT  部署脚本路径，默认 /opt/mbz/app/deploy/webhook-deploy.sh
  WEBHOOK_LOG_FILE       部署日志，默认 /opt/mbz/backup/webhook.log
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

REPO_FULL_NAME = os.environ.get("GITEE_REPO_FULL_NAME", "reki_z_z/mbz_0923").lower()
SECRET = os.environ.get("GITEE_WEBHOOK_SECRET", "")
PORT = int(os.environ.get("WEBHOOK_PORT", "9000"))
DEPLOY_SCRIPT = os.environ.get(
    "WEBHOOK_DEPLOY_SCRIPT", "/opt/mbz/app/deploy/webhook-deploy.sh"
)
LOG_FILE = os.environ.get("WEBHOOK_LOG_FILE", "/opt/mbz/backup/webhook.log")

# 最近一次触发的 commit 和时间；用于 Push 与 Pull Request 合并同时到达时去重。
LAST_DEPLOY = {"commit": "", "time": 0.0}


def sign(timestamp, secret):
    """按 Gitee 文档生成签名：HMAC-SHA256(secret, timestamp + "\\n" + secret)。"""
    key = secret.encode("utf-8")
    message = (str(timestamp) + "\n" + secret).encode("utf-8")
    digest = hmac.new(key, message, hashlib.sha256).digest()
    return urllib.parse.quote_plus(base64.b64encode(digest).decode("ascii"))


def valid_token(token, timestamp):
    """同时兼容签名模式和密码模式。"""
    if not token or not SECRET:
        return False

    token_bytes = token.encode("utf-8")
    secret_bytes = SECRET.encode("utf-8")

    # 密码模式：X-Gitee-Token 就是 WebHook 密码。
    if hmac.compare_digest(token_bytes, secret_bytes):
        return True

    # 签名模式：需要 X-Gitee-Timestamp，且时间误差不超过 1 小时。
    if not timestamp:
        return False
    try:
        timestamp_value = int(timestamp)
    except (TypeError, ValueError):
        return False
    if timestamp_value < 10 ** 12:
        timestamp_value *= 1000
    if abs(int(time.time() * 1000) - timestamp_value) > 3600 * 1000:
        return False

    expected = sign(timestamp, SECRET).encode("utf-8")
    return hmac.compare_digest(token_bytes, expected)


def start_deploy():
    """后台启动部署脚本；脚本内部用 flock 防止并发。"""
    log_file = open(LOG_FILE, "ab", buffering=0)
    try:
        subprocess.Popen(
            ["/bin/bash", DEPLOY_SCRIPT],
            cwd="/opt/mbz/app",
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=log_file,
            start_new_session=True,
            close_fds=True,
        )
    finally:
        log_file.close()


class WebhookHandler(BaseHTTPRequestHandler):
    server_version = "mbz-webhook"
    sys_version = ""

    def log_message(self, format_string, *args):
        # 不要记录请求头，避免把 X-Gitee-Token 写进日志。
        sys.stdout.write(
            "%s %s\n" % (self.log_date_time_string(), format_string % args)
        )
        sys.stdout.flush()

    def send_text(self, status, text):
        body = (text + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send_text(405, "method not allowed")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/hooks/gitee":
            self.send_text(404, "not found")
            return

        token = self.headers.get("X-Gitee-Token", "")
        timestamp = self.headers.get("X-Gitee-Timestamp", "")
        if not valid_token(token, timestamp):
            self.send_text(401, "unauthorized")
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_text(400, "bad content length")
            return
        if content_length <= 0 or content_length > 1024 * 1024:
            self.send_text(400, "bad body size")
            return

        raw_body = self.rfile.read(content_length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self.send_text(400, "bad json")
            return

        event = self.headers.get("X-Gitee-Event", "")
        event_lower = event.lower()
        hook_name = str(payload.get("hook_name", "")).lower()

        is_push = "push" in event_lower or "push" in hook_name
        is_pr = (
            "merge request" in event_lower
            or "pull request" in event_lower
            or "merge_request" in hook_name
        )
        if not is_push and not is_pr:
            self.send_text(202, "ignored event")
            return

        repository = payload.get("repository") or payload.get("project") or {}
        full_name = str(repository.get("full_name", "")).lower()
        if full_name and full_name != REPO_FULL_NAME:
            self.send_text(202, "ignored repository")
            return

        if is_push:
            ref = str(payload.get("ref", ""))
            if not ref:
                # WebHook 测试或非 push 数据；签名已通过，返回成功便于 Gitee 配置。
                self.send_text(200, "ok")
                return
            if ref != "refs/heads/master":
                self.send_text(202, "ignored branch")
                return
            if payload.get("deleted"):
                self.send_text(202, "ignored delete")
                return
            commit = str(payload.get("after", ""))
            label = "push %s" % ref
        else:
            pull_request = payload.get("pull_request") or {}
            action = str(payload.get("action", "")).lower()
            merged = (
                bool(payload.get("merged"))
                or bool(pull_request.get("merged"))
                or str(payload.get("state", "")).lower() == "merged"
                or str(pull_request.get("state", "")).lower() == "merged"
                or action in ("merge", "merged")
            )
            if not merged:
                self.send_text(202, "ignored pr action")
                return

            base = payload.get("base") or pull_request.get("base") or {}
            if isinstance(base, dict):
                target_branch = str(payload.get("target_branch") or base.get("ref", ""))
            else:
                target_branch = str(payload.get("target_branch") or base)
            if target_branch.lower() != "master":
                self.send_text(202, "ignored pr target")
                return

            commit = str(
                payload.get("merge_commit_sha")
                or pull_request.get("merge_commit_sha")
                or payload.get("after")
                or ""
            )
            label = "pull request merged into master"

        if (
            commit
            and commit == LAST_DEPLOY["commit"]
            and time.time() - LAST_DEPLOY["time"] < 300
        ):
            self.send_text(202, "duplicate")
            return

        print(
            "%s accepted %s %s"
            % (time.strftime("%Y-%m-%d %H:%M:%S"), label, commit[:12])
        )
        sys.stdout.flush()

        try:
            start_deploy()
        except Exception as exc:  # 启动失败要明确返回 500，Gitee 会显示失败
            print("failed to start deploy: %s" % exc)
            sys.stdout.flush()
            self.send_text(500, "deploy start failed")
            return

        if commit:
            LAST_DEPLOY["commit"] = commit
            LAST_DEPLOY["time"] = time.time()
        self.send_text(202, "deploy started")


def main():
    if len(SECRET) < 16:
        print("ERROR: GITEE_WEBHOOK_SECRET missing or shorter than 16 characters")
        return 1
    server = HTTPServer(("0.0.0.0", PORT), WebhookHandler)
    print("mbz-webhook listening on 0.0.0.0:%d" % PORT)
    sys.stdout.flush()
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
