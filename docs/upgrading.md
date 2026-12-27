# 更新与回退

先确认正在使用的 Skill 名称、来源仓库和提交。保存当前安装目录及自己的修改，查阅 CHANGELOG.md；不要直接在安装目录中拉取不明来源代码，也不要合并覆盖旧包。

将指定版本安装到一个新的空目录，保留整个安装单元及许可。用自己的去敏任务确认入口、所需工具、交接材料和关键脚本可用；特别核对价格、功能、授权和结果状态。验证范围取决于当前任务，不把结构检查通过当业务效果通过。

关闭使用该目录的客户端，将旧目录移到备份位置，再把完整新单元放到原位置，重新加载客户端。不同时保留两个同名 Skill 供客户端发现。若不能正常使用，关闭客户端、移走新版、恢复原目录并重新加载；项目业务资料单独保存，不随技能目录迁移或删除。

## 从旧仓库迁移

现有安装可以继续使用，调用名保持不变。以后从[主仓安装](../README.md#quick-start)。如需复现旧项目，请保留旧工作目录、数据库和当时锁定的 Git 提交。旧版安装记录见[迁移前清单](../validation/pre-monorepo-install.json)。

下表链接到迁移时的完整原仓快照，可查阅旧版说明、测试与验收材料。主仓 [catalog.json](../catalog.json) 统一固定五个安装目录的源码提交。

| 安装名 | 原仓库与提交 |
|---|---|
| `global-gtm-strategy-skill` | [global-gtm-strategy-skill · 44a0735f](https://github.com/NextVariable/global-gtm-strategy-skill/tree/44a0735f1e25c3da33cc085f9f5be8b1fe28b187) |
| `global-growth-content` | [global-growth-content-skill · 14f1bc3c](https://github.com/NextVariable/global-growth-content-skill/tree/14f1bc3cca917c751d140a074dc1fcc0f91f670e) |
| `global-launch-acquisition` | [global-launch-acquisition-skill · ec07552e](https://github.com/NextVariable/global-launch-acquisition-skill/tree/ec07552e97b385a098764fb3038ccee5dbbd1bbf) |
| `global-sales-retention` | [global-sales-retention-skill · f7f9fd25](https://github.com/NextVariable/global-sales-retention-skill/tree/f7f9fd258e23201a77d4e85ea606b8ababd941a6) |
| `global-growth-experiments` | [global-growth-experiments-skill · 5c81f26e](https://github.com/NextVariable/global-growth-experiments-skill/tree/5c81f26e4c4c12477f88c513306f28f431cb5de5) |
