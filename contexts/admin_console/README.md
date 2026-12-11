# admin_console（管理后台）

## 职责边界
运营侧管理能力：用户与权限、租户配置、内容审核、调用量与成本监控、审计日志。
**不含**：具体业务规则（只调用其他上下文的端口）。

## 核心用例
| 用例 | 说明 |
| --- | --- |
| `ManageUsers` | 用户/角色/权限的增删改查 |
| `ReviewContent` | 审核 AI 生成的题目与话术 |
| `MonitorUsage` | 统计 token 消耗、调用量、失败率 |
| `ViewAuditLog` | 关键操作审计追溯 |

## 领域对象
`AdminUser`、`Role`、`Permission`、`TenantConfig`、`AuditLog`、`UsageMetric`

## 关键约束
- 所有写操作必须落审计日志（操作人、对象、变更前后）
- 权限校验在应用层完成，不依赖前端隐藏按钮

## 依赖
- 允许：`shared.infrastructure.db`、`config`、`observability`
- 禁止：直接操作其他上下文的领域对象；跨上下文操作一律走端口

## 内部目录约定
```
admin_console/
├── domain/
├── application/
├── infrastructure/
└── api.py
```
