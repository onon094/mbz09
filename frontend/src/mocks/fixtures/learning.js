/**
 * 课程 Mock 数据（明确虚构，仅用于 UI 演示）。
 *
 * 课程、章节、视频、学习进度的真实来源是老师平台，由本系统后端代理转发。
 * 本文件只在本系统后端就绪前提供占位数据，不代表任何真实课程。
 *
 * 字段刻意使用后端风格的 snake_case，由 api/learning.js 的 adapt 归一为前端模型，
 * 便于将来换成真实响应时只改 adapter，不动组件。
 *
 * 封面不引用任何真实图片或机构，仅用 theme 生成渐变占位。
 */

export const MOCK_COURSES = [
  {
    course_id: 'demo-ds-01',
    title: '数据结构与算法 · 基础篇（演示课程）',
    teacher_name: '李老师',
    intro:
      '从线性表、栈与队列讲到二叉树与图，配合可视化图示理解复杂度取舍。本课程为演示数据，非真实课程内容。',
    theme: 'indigo',
    chapter_count: 3,
    video_count: 9,
    completed_video_count: 4,
    progress_percent: 44,
    last_video_id: 'demo-ds-01-v05',
    last_video_title: '3-2 链表的插入与删除',
    last_studied_at: '2026-12-10T13:20:00Z',
    status: 'learning',
    chapters: [
      {
        chapter_id: 'demo-ds-01-c1',
        title: '第 1 章 复杂度与线性表',
        videos: [
          { video_id: 'demo-ds-01-v01', title: '1-1 时间复杂度直观理解', duration_seconds: 742, completed: true },
          { video_id: 'demo-ds-01-v02', title: '1-2 空间复杂度与常见误区', duration_seconds: 615, completed: true },
          { video_id: 'demo-ds-01-v03', title: '1-3 顺序表的实现', duration_seconds: 903, completed: true },
        ],
      },
      {
        chapter_id: 'demo-ds-01-c2',
        title: '第 2 章 栈与队列',
        videos: [
          { video_id: 'demo-ds-01-v04', title: '2-1 栈的典型应用', duration_seconds: 688, completed: true },
          { video_id: 'demo-ds-01-v05', title: '3-2 链表的插入与删除', duration_seconds: 812, completed: false },
          { video_id: 'demo-ds-01-v06', title: '2-3 循环队列的判空判满', duration_seconds: 574, completed: false },
        ],
      },
      {
        chapter_id: 'demo-ds-01-c3',
        title: '第 3 章 二叉树',
        videos: [
          { video_id: 'demo-ds-01-v07', title: '3-1 二叉树的遍历方式', duration_seconds: 991, completed: false },
          { video_id: 'demo-ds-01-v08', title: '3-2 二叉搜索树的增删', duration_seconds: 866, completed: false },
          { video_id: 'demo-ds-01-v09', title: '3-3 平衡树的取舍', duration_seconds: 1045, completed: false },
        ],
      },
    ],
  },
  {
    course_id: 'demo-math-02',
    title: '高等数学 · 极限与导数（演示课程）',
    teacher_name: '王老师',
    intro: '以几何直观建立极限概念，再过渡到导数与单调性判断。演示数据，非真实课程。',
    theme: 'sky',
    chapter_count: 3,
    video_count: 6,
    completed_video_count: 6,
    progress_percent: 100,
    last_video_id: 'demo-math-02-v06',
    last_video_title: '3-2 单调性与极值',
    last_studied_at: '2026-12-06T09:05:00Z',
    status: 'completed',
    chapters: [
      {
        chapter_id: 'demo-math-02-c1',
        title: '第 1 章 极限',
        videos: [
          { video_id: 'demo-math-02-v01', title: '1-1 数列极限的直观定义', duration_seconds: 705, completed: true },
          { video_id: 'demo-math-02-v02', title: '1-2 两个重要极限', duration_seconds: 828, completed: true },
        ],
      },
      {
        chapter_id: 'demo-math-02-c2',
        title: '第 2 章 导数',
        videos: [
          { video_id: 'demo-math-02-v03', title: '2-1 导数的几何意义', duration_seconds: 662, completed: true },
          { video_id: 'demo-math-02-v04', title: '2-2 求导法则整理', duration_seconds: 749, completed: true },
        ],
      },
      {
        chapter_id: 'demo-math-02-c3',
        title: '第 3 章 导数的应用',
        videos: [
          { video_id: 'demo-math-02-v05', title: '3-1 函数图像与导数符号', duration_seconds: 613, completed: true },
          { video_id: 'demo-math-02-v06', title: '3-2 单调性与极值', duration_seconds: 884, completed: true },
        ],
      },
    ],
  },
  {
    course_id: 'demo-eng-03',
    title: '大学英语 · 学术写作入门（演示课程）',
    teacher_name: '陈老师',
    intro: '从句子结构到段落衔接，再到摘要写作。演示数据，非真实课程。',
    theme: 'teal',
    chapter_count: 3,
    video_count: 7,
    completed_video_count: 1,
    progress_percent: 14,
    last_video_id: 'demo-eng-03-v02',
    last_video_title: '1-2 学术句式的常见问题',
    last_studied_at: '2026-12-11T02:40:00Z',
    status: 'learning',
    chapters: [
      {
        chapter_id: 'demo-eng-03-c1',
        title: '第 1 章 句子与句式',
        videos: [
          { video_id: 'demo-eng-03-v01', title: '1-1 主谓一致与长句拆分', duration_seconds: 588, completed: true },
          { video_id: 'demo-eng-03-v02', title: '1-2 学术句式的常见问题', duration_seconds: 634, completed: false },
          { video_id: 'demo-eng-03-v03', title: '1-3 连接词的层次', duration_seconds: 512, completed: false },
        ],
      },
      {
        chapter_id: 'demo-eng-03-c2',
        title: '第 2 章 段落组织',
        videos: [
          { video_id: 'demo-eng-03-v04', title: '2-1 主题句与支撑句', duration_seconds: 671, completed: false },
          { video_id: 'demo-eng-03-v05', title: '2-2 段落之间的过渡', duration_seconds: 546, completed: false },
        ],
      },
      {
        chapter_id: 'demo-eng-03-c3',
        title: '第 3 章 摘要写作',
        videos: [
          { video_id: 'demo-eng-03-v06', title: '3-1 摘要的四要素', duration_seconds: 702, completed: false },
          { video_id: 'demo-eng-03-v07', title: '3-2 改写与降重', duration_seconds: 655, completed: false },
        ],
      },
    ],
  },
  {
    course_id: 'demo-py-04',
    title: 'Python 程序设计 · 从零开始（演示课程）',
    teacher_name: '赵老师',
    intro: '环境搭建、基础语法、文件与异常处理。演示数据，非真实课程。',
    theme: 'amber',
    chapter_count: 3,
    video_count: 6,
    completed_video_count: 0,
    progress_percent: 0,
    last_video_id: null,
    last_video_title: null,
    last_studied_at: null,
    status: 'not_started',
    chapters: [
      {
        chapter_id: 'demo-py-04-c1',
        title: '第 1 章 环境与基础语法',
        videos: [
          { video_id: 'demo-py-04-v01', title: '1-1 解释器与虚拟环境', duration_seconds: 623, completed: false },
          { video_id: 'demo-py-04-v02', title: '1-2 变量、类型与运算', duration_seconds: 781, completed: false },
        ],
      },
      {
        chapter_id: 'demo-py-04-c2',
        title: '第 2 章 流程控制与函数',
        videos: [
          { video_id: 'demo-py-04-v03', title: '2-1 条件与循环的写法', duration_seconds: 834, completed: false },
          { video_id: 'demo-py-04-v04', title: '2-2 函数参数与返回值', duration_seconds: 756, completed: false },
        ],
      },
      {
        chapter_id: 'demo-py-04-c3',
        title: '第 3 章 文件与异常',
        videos: [
          { video_id: 'demo-py-04-v05', title: '3-1 读写文件的最佳实践', duration_seconds: 692, completed: false },
          { video_id: 'demo-py-04-v06', title: '3-2 异常处理与上下文管理器', duration_seconds: 877, completed: false },
        ],
      },
    ],
  },
  {
    course_id: 'demo-net-05',
    title: '计算机网络 · 协议基础（演示课程）',
    teacher_name: '刘老师',
    intro: '分层模型、TCP 与 UDP、HTTP 演进。演示数据，非真实课程。',
    theme: 'rose',
    chapter_count: 3,
    video_count: 7,
    completed_video_count: 5,
    progress_percent: 71,
    last_video_id: 'demo-net-05-v06',
    last_video_title: '3-1 HTTP/1.1 与 HTTP/2',
    last_studied_at: '2026-12-09T07:15:00Z',
    status: 'learning',
    chapters: [
      {
        chapter_id: 'demo-net-05-c1',
        title: '第 1 章 分层模型',
        videos: [
          { video_id: 'demo-net-05-v01', title: '1-1 OSI 与 TCP/IP 对照', duration_seconds: 640, completed: true },
          { video_id: 'demo-net-05-v02', title: '1-2 封装与解封装', duration_seconds: 588, completed: true },
          { video_id: 'demo-net-05-v03', title: '1-3 常见故障定位思路', duration_seconds: 725, completed: true },
        ],
      },
      {
        chapter_id: 'demo-net-05-c2',
        title: '第 2 章 传输层',
        videos: [
          { video_id: 'demo-net-05-v04', title: '2-1 TCP 三次握手与四次挥手', duration_seconds: 918, completed: true },
          { video_id: 'demo-net-05-v05', title: '2-2 拥塞控制直觉', duration_seconds: 803, completed: true },
        ],
      },
      {
        chapter_id: 'demo-net-05-c3',
        title: '第 3 章 应用层',
        videos: [
          { video_id: 'demo-net-05-v06', title: '3-1 HTTP/1.1 与 HTTP/2', duration_seconds: 869, completed: false },
          { video_id: 'demo-net-05-v07', title: '3-2 HTTPS 握手要点', duration_seconds: 934, completed: false },
        ],
      },
    ],
  },
]

/** 列表接口只返回统计字段，不返回章节明细（模拟后端分页/轻量化响应）。 */
export function toCourseSummary(course) {
  const { chapters, ...summary } = course
  return summary
}

export function findMockCourse(courseId) {
  return MOCK_COURSES.find((course) => course.course_id === courseId) || null
}
