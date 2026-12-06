# 知识库协作图源与生成

[协作图与职责说明](../ARCHITECTURE_MAPS.md#repositories) · [高清原图（点击放大）](https://raw.githubusercontent.com/kongbu0621/llm-wiki-core/3a5fb3c35dffb09598d8182ee730a32daf24c349/docs/diagrams/knowledge-repositories.png) · [SVG](knowledge-repositories.svg) · [Mermaid 源码](knowledge-repositories.mmd)

本图含 7 个 Public 组件与 2 个 Private 仓库，共 9 个节点、4 个职责区域、14 条连线。两个私有仓库的名称与职责经所有者确认公开，仓库内容仍由各自权限保护；公共组件可由不同应用复用。实线表示已有接口或机制，虚线按标注表示计划接入或按需组合；不表示全部实现、安装或部署完成。

固定深色背景 `#181a1b`、深蓝节点 `#162b40`、浅蓝文字 `#98c8ff` 与细灰连线 `#777e87`。SVG 使用固有宽高及原生文字；PNG 以两倍比例导出，尺寸为 3124 × 4054 像素。点击图或高清链接直接打开固定提交的 PNG 原始地址，浏览器可切换适合窗口和原始尺寸并滚动查看；使用原图域名，避免 GitHub 同仓页面导航拦截 `?raw=true`。

编辑唯一 `.mmd` 图源后，将 SVG 和 PNG 一起生成并提交。使用已有 Mermaid CLI 12.2.0 / Mermaid 12.3.0、Firefox 与 Noto Sans CJK SC 字体；不同版本或字体可能改变布局。保留 `htmlLabels: false` 和 `flowchart.useMaxWidth: false`。

```sh
mmdc -i docs/diagrams/knowledge-repositories.mmd -o docs/diagrams/knowledge-repositories.svg -b '#181a1b' -I knowledge-repositories
mmdc -i docs/diagrams/knowledge-repositories.mmd -o docs/diagrams/knowledge-repositories.png -b '#181a1b' -I knowledge-repositories -s 2
```

自定义浏览器配置用 `--puppeteerConfigFile`。提交前核对节点、连线、职责与状态，检查中文、边框和连线标签，以及图片链接和实际放大效果；图示验证不替代组件实现验收。

本仓维护公共图源及 SVG／PNG；其他 README 引用包含该图稿的固定提交。工作台和 Local Hand 保留同图快照时，须核对与指定公共提交字节一致，不独立改画。职责或连线变化时先更新图源与职责表，再同步各 README。
