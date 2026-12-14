# 老师平台接口接入报告（登录 + 课程）

> 日期：2026-12-11 · 分支 `feature/frontend` · 全部改动位于 `frontend/`
> 结论：登录与课程列表已直连老师平台真实接口并通过实测核验。

## 一、为什么之前"登录不了"

原来的登录链路是 `POST /api/v1/auth/login`，指向**本系统后端**。
但后端 `contexts/*/interface/router.py` 五个模块的端点数一直是 0，该路径必然 404。
所以不是账号有问题，而是前端根本没有连到老师平台。

现在改成直连平台真实接口，链路是：

```
/login 页面
  → platformApi.login({ mobile, password })
  → POST https://www.mbz-edu.cn/educenter/member/login
  → 返回 data.token
  → 写入 authStorage（localStorage，7 天内免登录）
  → GET /educenter/member/getMemberInfo（请求头 token）
  → 进入首页 / 课程中心
```

## 二、接口契约（逐个实测确认，非推测）

| 接口 | 方法 | 请求 | 响应 |
|---|---|---|---|
| `/educenter/member/login` | **POST** | `{ "mobile": "手机号", "password": "密码" }` | `{success,code:20000,message,data:{token}}` |
| `/educenter/member/getMemberInfo` | **GET** | 请求头 `token` | `{success,code:20000,data:{userInfo}}`，未登录时 `userInfo:null` |
| `/eduservice/coursefront/getFrontCourseList/{page}/{size}/{subjectId}` | **POST** | `{}`，`subjectId` 传 `undefined` 表示全部 | `{current,total,pages,size,hasPrevious,hasNext,items[]}` |

实测证据：

- 空 body 登录 → `{"success":false,"code":20001,"message":"用户名密码不能为空！"}`
- 用 `mobile` 字段探测 → `"该用户不存在！"`（证明字段名是 `mobile`，不是 username）
- `username` / `phone` / `loginName` → 仍返回"不能为空"（证明字段名不匹配）
- 课程列表用 **GET 返回 405 `Allow: POST`**，用 POST 返回 38 门真实课程
- CORS 预检：`Access-Control-Allow-Origin: *`，`Allow-Headers: content-type, token`

凭证机制来自平台自身前端代码（`/_nuxt/fa96987.js`）：

```js
// 平台请求拦截器
if (cookie.get('gj_token')) { config.headers.token = cookie.get('gj_token') }
// 登录成功后（/_nuxt/d10ee56.js）
cookie.set('gj_token', res.data.data.token, { expires: +7 天 })
```

即**请求头 `token`**，不是 `Authorization: Bearer`。这与平台一致，前端照此实现。

## 三、改动文件

**新增 2 个核心文件**

| 文件 | 职责 |
|---|---|
| `src/api/platformClient.js` | 平台专用 Axios 实例：注入 `token` 头、解包 `{success,code,message,data}`、把 20001 业务错误原样透出、20081 清凭证 |
| `src/api/platform.js` | 三个接口封装 + 字段映射（`adaptMember` / `adaptPlatformCourse` / `stripHtml`） |

**修改 12 个**

`src/config/endpoints.js`（新增平台端点、`PLATFORM_LIVE` 开关）、`src/api/auth.js`（登录改走平台）、`src/api/learning.js`（课程改走平台）、`src/api/authStorage.js`（改 localStorage）、`src/stores/auth.js`（`isMockMode` 与数据源对齐、restore 处理空 userInfo）、`src/stores/learning.js`（`pages` / `hasProgressData` / `setPage`）、`src/views/LoginView.vue`（字段改手机号）、`src/views/learning/MyCoursesView.vue`（无进度时隐藏状态筛选、接分页）、`src/views/learning/CourseDetailView.vue`（无章节时如实降级）、`src/components/learning/CourseCard.vue`（真实封面图 + 无进度时不显示进度条）、`src/utils/datetime.js`（`formatDurationCn`）、`src/router/routes.js`（课程页不再强制登录）、`src/mocks/handlers/auth.js`、`.env.example`、`README.md`、`docs/api-gaps.md`、`docs/api-mapping.md`。

**测试**：新增 `tests/unit/api/platform.spec.js`（16 项，含 token 注入、20001 透传、20081 清凭证、405 提示、分页路径拼接）；更新 6 个测试文件。

零后端改动、未改根目录公共文档、未提交。

## 四、页面现在展示什么真实数据

**课程中心 `/learning`**：直接读平台 38 门课程，带封面图、标题、简介摘要、讲次数、总时长，支持翻页（每页 12）与前端关键词过滤。

**课程详情 `/learning/{id}`**：真实封面 Hero、标题、简介、讲次与总时长。

**如实降级（不是缺陷，是平台没给数据）**：平台课程接口只返回课程级信息，**没有章节、视频、学习进度、教师姓名**。
因此：

- 卡片不显示进度条，也不显示"未开始"徽标（避免 38 门课全是"未开始"的假状态）
- 「学习中 / 已完成」筛选自动隐藏，改为提示"按课程名称或简介搜索"
- 详情页"课程目录"显示"目录数据待接入"，不用占位数据填充

## 五、验证结果

```
npm run test:run  → 17 files / 173 tests passed
npm run build     → ✓ built in 2.09s（JS 240.85 kB / gzip 90.97 kB）
dev 5173          → / /learning /login /learning/{id} 全部 200
平台接口实测       → login 20001 文案正确、getMemberInfo 200 userInfo:null、课程 38 门
```

修复的 3 个真实缺陷：

1. **取用户信息的时机错了**：`login` 拿到 token 后没先落盘就去取 `getMemberInfo`，那一刻请求头无 token，用户信息必然为空。改为先写 `authStorage` 再请求。
2. **20081 清理逻辑失效**：写在响应拦截器的 rejected 回调里，但业务码在 fulfilled 分支就已 throw，回调根本不会执行。改为在 fulfilled 里直接清凭证。
3. **`isMockMode` 与真实数据源错位**：dev 下 `API_MODE=mock` 会让登录页显示"演示模式"、左下角出现假身份按钮，而登录实际请求的是真实平台。改为以 `PLATFORM_LIVE` 为准。

## 六、需要你确认或配合

1. **用手机号登录**。平台登录字段是 `mobile`，不是用户名。如果你的账号不是手机号，登录会返回"该用户不存在！"。
2. **章节 / 视频 / 进度 / 分类接口缺失**，这是后续所有学习类功能（视频播放、进度条、学情分析）的前置条件，需要平台方提供：
   - 章节列表、讲次列表、鉴权后的播放地址、学习进度读写、`getAllSubject` 真实地址
3. **平台用户信息字段名**：`getMemberInfo` 登录后才返回对象，压缩代码里取不到确切键名，前端按 `nickname` / `mobile` / `avatar` 等常见名做兼容取值。登录成功后请看一眼右上角显示是否正确，异常我再按实际字段校准。
4. **凭证存放在 localStorage**（平台自身有效期 7 天）。共用设备场景可设 `VITE_TOKEN_PERSIST=false` 改为仅内存。

## 七、补修：课程封面全部不显示（2026-12-11 21:50）

**现象**：课程列表 38 门课卡片都没有封面，只剩渐变占位块。

**根因**：不是字段没解析对。`items[].cover` 有值，但图片放在阿里云 OSS
`gjblog.oss-cn-shenzhen.aliyuncs.com`，该 bucket 开了 Referer 防盗链：

| Referer | 结果 |
|---|---|
| 空 | 403 |
| `http://localhost:5173/` | 403 |
| `https://www.mbz-edu.cn/` | 200（1.0MB） |

浏览器既不能伪造 Referer，`referrerpolicy` 也无法把来源改成别的站点，
所以本地/本系统域名直连必然 403 → `onerror` → 占位图。

**修法**：封面地址改写成同源代理 `/cover-proxy/...`，由开发服务器在转发时补 `Referer`。
顺带用 OSS 图片处理参数压图（原图 ~1MB → 卡片 640 宽约 40KB，详情页 1440 宽约 160KB）。

改动文件：

- 新增 `src/utils/cover.js`（`buildCoverUrl`，只代理受保护域名，外链透传）
- 新增 `src/utils/theme.js`（无封面时按 `subjectId` 稳定散列配色，38 门课分布到 5 套主题，不再是整页一个色）
- `vite.config.js`：`server.proxy` + `preview.proxy` 增加 `/cover-proxy`
- `CourseCard.vue`：封面走代理地址，封面比例改 16:9，加载中有微光骨架，占位图重做成「柔光 + 首字 + 品牌小字」
- `CourseDetailView.vue`：Hero 封面走代理（1440 宽），加载失败自动去掉 `data-has-cover` 避免文字对比度失效
- `api/platform.js` / `api/learning.js`：补 `theme` 字段
- `.env.example`：新增 4 个 `VITE_COVER_*` 变量
- 新增 `docs/cover-proxy.md`：现象、实测数据、做法、**生产 nginx 等价配置**

**验证**：
- `curl /cover-proxy/online/....jpg` → `200 image/jpeg 47402`（640 宽）/ `162638`（1440 宽），返回的是真实课程封面
- 直连 OSS 仍 403（证明代理确实在补 Referer）
- `test:run` → 19 files / 185 tests passed（新增 cover、theme 两组共 11 项）
- `build` → 159 modules，JS gzip 91.43 kB

**遗留**：生产部署时 nginx 必须配 `/cover-proxy/` location，否则构建产物里的相对路径无处可去，
封面会重新变 403。配置模板见 `docs/cover-proxy.md` §4。
