# 阶段 2 交付报告

日期：2026-12-11｜分支：`feature/frontend`｜阶段：2（首页 / 我的课程 / 课程详情 / 智能客服悬浮窗）

## 一、实际修改文件

### 新增（11 个源文件 + 4 个测试文件）

| 文件 | 作用 |
|---|---|
| `src/mocks/fixtures/learning.js` | 5 门虚构演示课程（含章节与讲次），snake_case 模拟后端 |
| `src/mocks/handlers/learning.js` | `learning/courses`（筛选/搜索/分页 + counts）、`learning/course`（含 404） |
| `src/api/learning.js` | 课程接口 + 字段归一（`adaptCourse` / `adaptCourseList`），组件只消费前端模型 |
| `src/stores/learning.js` | 课程缓存、筛选状态、请求竞态保护（`requestSeq`） |
| `src/utils/datetime.js` | UTC 存储 → UTC+8 展示、相对日期、时长格式化 |
| `src/components/learning/CourseCard.vue` | 课程卡片：渐变封面占位、状态徽标、进度条、行动文案 |
| `src/components/sales/SalesChatWidget.vue` | 智能客服悬浮窗基础版（可开合、快捷问题、演示回复、Esc 关闭） |
| `src/views/learning/MyCoursesView.vue` | 我的课程（状态筛选、搜索防抖、加载/空/错态） |
| `src/views/learning/CourseDetailView.vue` | 课程详情（进度环、章节目录手风琴、继续学习定位） |
| `tests/unit/api/learning.spec.js` | 字段归一、分页解包、状态推断、脏数据过滤 |
| `tests/unit/components/course-card.spec.js` | 卡片文案、跳转、进度 aria、空记录 |
| `tests/unit/components/sales-chat.spec.js` + `sales-chat-real.spec.js` | 交互流程 + real 模式禁用验证 |
| `tests/unit/views/my-courses.spec.js` + `course-detail.spec.js` | 页面级加载/空/错/筛选/折叠 |
| `tests/unit/utils/datetime.spec.js` | 时区转换与跨日、跨年边界 |

### 修改（7 个）

| 文件 | 改动 |
|---|---|
| `src/views/Home.vue` | 整页重设计：Hero、四个智能服务入口、继续学习、平台边界、运行状态 |
| `src/router/routes.js` | `/learning` 换真实页面；新增 `/learning/:courseId`；`/courses/:courseId` 改为带参重定向 |
| `src/layouts/StudentLayout.vue` | 挂载智能客服悬浮窗（替换原占位 slot） |
| `src/api/index.js` | 导出 `learningApi`、`COURSE_STATUS` |
| `src/config/endpoints.js` | 新增 `LEARNING_ENDPOINTS`（可用 `VITE_LEARNING_*` 覆盖） |
| `src/mocks/registry.js` | 合并 `learningHandlers` |
| `src/stores/index.js` | 导出 `useLearningStore` |
| `README.md` / `docs/api-gaps.md` | 更新目录、环境变量、路由、G-04 状态 |

> 未修改后端、未改根目录公共文档、未改 `requirements.txt`、未提交。

## 二、页面完成情况

| 页面 | 路由 | 状态 |
|---|---|---|
| 首页 | `/` | ✅ Hero + 四个智能服务入口（客服可直开悬浮窗，其余跳转）+ 继续学习（登录且有学习中课程时）+ 平台边界 + health 状态 |
| 我的课程 | `/learning` | ✅ 状态筛选（含计数）、关键词搜索（300ms 防抖）、卡片网格、加载/空/错态、响应式 |
| 课程详情 | `/learning/:courseId` | ✅ 进度环、章节目录手风琴、上次学到定位、继续学习按钮、404 与错误态区分 |
| 智能客服 | 全站悬浮 | ✅ 基础版：开合、欢迎语、快捷问题、关键词演示回复、Esc 关闭、移动端自适应、real 模式禁用 |
| 视频学习 | `/learning/:courseId/:videoId` | 仍为阶段 4 占位（三栏布局已就绪） |

响应式：Hero 在 1024px 以上切两栏；卡片网格 `auto-fill minmax(255px)`，移动端降为 220px；工具栏在 768px 以下纵向堆叠；客服面板移动端收窄为屏宽减边距。

## 三、测试结果

```text
npm run test:run   → 16 files / 152 tests passed
npm run build      → ✓ built，JS 233.41 kB (gzip 88.19 kB)，CSS 49.78 kB (gzip 8.73 kB)
npm run dev        → localhost:5173；/ /learning /learning/demo-ds-01 /login 均 200
git diff --check   → 通过
```

过程中修掉 1 个真实缺陷：**我的课程页首次渲染会先闪一次空态**（初始 `loaded=false` 且 `loading=false` 时被判为空），已改为「未 loaded 且无错误即显示骨架」。另外修正 3 处自己写错的测试期望（未知状态应结合进度推断、跨年判定应按日期年份、组件 `name` 在 SFC 编译后不可靠）。

## 四、接口状态

| 接口 | 状态 | 说明 |
|---|---|---|
| `learning/courses` | **Mock 可用 / real blocked** | 后端代理端点 `/learning/courses` 未实现 |
| `learning/course` | **Mock 可用 / real blocked** | 同上，含 404 分支 |
| 客服会话（source=sales） | **无接口** | 本地演示回复，界面持续标注「演示会话」，real 模式禁用输入 |
| `GET /health`、`/health/ready` | **real 可联调** | 唯一已确认接口 |

未编造任何业务 URL：Mock 以 `module/action` 为键，端点集中在 `config/endpoints.js` 并标注为待确认默认值。

## 五、与任务书的偏差（需组长同步）

任务书 v1.1 §7 把阶段 2 描述为「智能客服：首页四智能体叙事、客服悬浮窗外壳、会话列表与消息组件」。本轮按你的指令额外完成了**我的课程、课程卡片、课程详情**，实际范围大于任务书描述。

因本轮明确「不修改根目录公共文档」，任务书未同步。建议组长把 §7 阶段 2 改为「首页 / 我的课程 / 课程详情 / 客服外壳」，§6 页面表中 `/learning` 与 `/learning/:courseId` 的「阶段」标注也可去掉。

## 六、遗留问题

1. **后端课程代理与认证端点仍缺**（`/auth/*`、`/learning/*`），真实模式会 404 并明确报错，不会静默降级。
2. 视频播放、进度写入属阶段 4；详情页已明确提示「播放与进度功能在后续阶段接入」。
3. 客服真实会话（G-06）未接；当前仅基础交互外壳，不落库、不调接口。
4. 课程封面用主题渐变 + 首字占位，未使用任何真实图片，避免虚构；拿到授权封面后可替换 `CourseCard` 的封面区。
5. 分页组件未启用（演示课程 5 门 < pageSize 12），`Pagination` 与后端分页契约已就绪。
6. 搜索当前由 Mock 在内存过滤；真实后端若只支持服务端搜索，`learningApi.listCourses` 的 `keyword` 参数已透传，无需改页面。
7. `counts` 为可选扩展字段，后端不返回时筛选标签自动隐藏数字（已在 `api-gaps.md` G-04 记录）。
