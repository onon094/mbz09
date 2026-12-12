# 课程封面为什么会 404/403，以及怎么修

> 结论先行：**不是前端写错了，是平台图片服务器开了 Referer 防盗链。** 前端无法绕过，必须由服务端代理补 Referer。

## 一、现象

课程列表 38 门课，卡片上全部没有封面，只剩渐变占位块。

## 二、实测定位（2026-12-11）

课程接口本身是正常的，封面字段有值：

```
POST /eduservice/coursefront/getFrontCourseList/1/2/undefined  { }
→ items[0].cover = https://gjblog.oss-cn-shenzhen.aliyuncs.com/online/2da3e8cf....jpg
```

直接用 curl 请求这个图片地址，结果取决于 Referer：

| 请求头 Referer | 结果 |
|---|---|
| 不带 Referer | **403** |
| `http://localhost:5173/` | **403** |
| `https://www.mbz-edu.cn/` | **200**，1,035,602 字节 |

也就是说 bucket 的防盗链白名单里只有平台自己的域名，且**不允许空 Referer**。

浏览器侧没有任何办法：`referrerpolicy` 只能「少发或不发」Referer，不能把它改成别的站点；JS 也无法设置 `Referer` 头。所以从 `localhost` 或未来的本系统域名直连，必然 403，`<img>` 的 `onerror` 触发，界面回退到占位块。

## 三、做法

前端把封面地址改写成**同源代理路径**，由服务器转发时补上白名单内的 Referer：

```
平台地址  https://gjblog.oss-cn-shenzhen.aliyuncs.com/online/xxx.jpg
前端使用  /cover-proxy/online/xxx.jpg?x-oss-process=image/resize,w_640/quality,q_80
```

- 改写逻辑：`src/utils/cover.js` 的 `buildCoverUrl()`（只改写该 OSS 域名，外链原样透传）
- 开发/预览代理：`vite.config.js` 的 `server.proxy` 与 `preview.proxy`
- 顺带用 OSS 图片处理参数压图：原图 ~1MB，卡片取 `w_640` 后约 40KB，一页 12 张从 12MB 降到 0.5MB

## 四、生产环境必须做同样的事

构建产物里是 `/cover-proxy/...` 的**相对路径**，静态托管环境下没有这个 location，封面会退回 403 → 占位图。nginx 需要等价配置：

```nginx
location /cover-proxy/ {
    proxy_pass https://gjblog.oss-cn-shenzhen.aliyuncs.com/;
    proxy_set_header Referer "https://www.mbz-edu.cn/";
    proxy_set_header Host gjblog.oss-cn-shenzhen.aliyuncs.com;
    proxy_ssl_server_name on;
    proxy_hide_header Access-Control-Allow-Origin;
    # 图片基本不变，可加一层缓存
    expires 7d;
}
```

如果正式域名将来也被加进 OSS 白名单，可以反过来：把 `VITE_COVER_PROXY_PREFIX` 设为空字符串，前端直接使用原始 OSS 地址，不再代理。

## 五、涉及的环境变量

| 变量 | 默认值 | 作用 |
|---|---|---|
| `VITE_COVER_OSS_ORIGIN` | `https://gjblog.oss-cn-shenzhen.aliyuncs.com` | 需要被代理的图片源 |
| `VITE_COVER_PROXY_PREFIX` | `/cover-proxy` | 同源代理前缀，置空则关闭代理 |
| `VITE_COVER_REFERER` | `https://www.mbz-edu.cn/` | 服务端转发时补的 Referer（Vite 代理用；nginx 侧写在配置里） |
| `VITE_COVER_RESIZE` | `true` | 是否给 OSS 图片加缩放参数 |

## 六、验证方式

```bash
# 1. 直连必然 403
curl -o /dev/null -w '%{http_code}\n' 'https://gjblog.oss-cn-shenzhen.aliyuncs.com/online/xxx.jpg'

# 2. 走代理应 200 且返回 image/jpeg
curl -o /dev/null -w '%{http_code} %{content_type} %{size_download}\n' \
  'http://localhost:5173/cover-proxy/online/xxx.jpg?x-oss-process=image/resize,w_640/quality,q_80'
```

实测结果：`200 image/jpeg 47402`。

## 七、附：无封面时的兜底

Mock 数据没有封面（刻意不引用真实图片）。此时卡片显示渐变底 + 柔光 + 课程首字 + 「码帮智 · 智能课程」小字，
主题色由 `src/utils/theme.js` 按 `subjectId` 稳定散列（38 门课分布在 5 套配色上，不会整页一个色）。
图片加载中还有一层微光骨架，避免先空白再跳图。
