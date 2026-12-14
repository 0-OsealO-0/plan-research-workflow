# 先见 × 研迹 · 文件交换约定 v1

这是研迹一侧提供的离线接口。没有账号绑定、网络同步或对先见数据库的写入。UTF-8 JSON，版本由 schema 指定。只接受自己信任的文件。

## 先见 → 研迹

首页「从先见导入」兼容先见原型 app.js 的导出动作产生的「先见-我的记录.json」。仅取 profile 中的 major、grade、hours、school、interest 和顶层 dir（映射为 direction）。保留原始专业和方向代码，例如 ee、comm。每个值是最多 500 字的字符串。学校和兴趣默认不选。新接口可以只提供精简版画像，payload 中至少有一个非空字段：

```json
{"schema":"xianjian-yanji/1","type":"profile","payload":{"major":"ee","grade":"大一","hours":"4-6","direction":"comm","interest":"音乐"}}
```

见 journey.profile。没有选择的字段、原始存档和历史笔记不会写进项目。画像随项目保存在 journey.json；「材料与画像」可清除。由此产生的课题、已导出的副本或已确认的模型请求不会被自动删除。

## 研迹 → 先见（预留）

在「研究路线 / 写作」中打开「导出给先见」。project 表示未完成的项目，achievement 表示用户确认的成果。用户填写摘要并预览才会保存。先见尚未实现接收，请勿用此文件替换先见存档。

```json
{"schema":"xianjian-yanji/1","type":"achievement","payload":{"title":"校园声音研究","stage":"outcome","summary":"比较两种滤波方法","contribution":"独立设计实验，AI 辅助整理文字","url":"https://example.org/study"}}
```

payload 必填 title、summary、stage。stage 取 explore、idea、read、experiment、write、outcome。contribution 和 url 可省略。url 仅接受不含登录信息的 HTTPS 链接。接收端应拒绝未知版本，按白名单读取字段、预览后再导入，不应据此推定用户已掌握某项技能。
