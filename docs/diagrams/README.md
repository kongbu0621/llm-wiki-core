# 知识库协作图源与生成

[协作图与职责说明](../ARCHITECTURE_MAPS.md#repositories) · [高清原图（点击放大）](knowledge-repositories.png?raw=true) · [SVG](knowledge-repositories.svg) · [Mermaid 源码](knowledge-repositories.mmd)

本图含 7 个公共组件、宿主应用和经验内容库两个角色，共 9 个节点、4 个职责区域、14 条连线。宿主角色不指向维护者的私有项目，公共组件可由不同应用复用。实线表示已有接口或机制，虚线按标注表示计划接入或按需组合；不表示全部实现、安装或部署完成。

固定深色背景 `#181a1b`、深蓝节点 `#162b40`、浅蓝文字 `#98c8ff` 与细灰连线 `#777e87`。SVG 使用固有宽高及原生文字；PNG 以两倍比例导出。点击图或高清链接打开带 `?raw=true` 的 PNG，浏览器可切换适合窗口和原始尺寸并滚动查看。

编辑唯一 `.mmd` 图源后，将 SVG 和 PNG 一起生成并提交。使用已有 Mermaid CLI 12.2.0 / Mermaid 12.3.0、Firefox 与 Noto Sans CJK SC 字体；不同版本或字体可能改变布局。保留 `htmlLabels: false` 和 `flowchart.useMaxWidth: false`。

```sh
mmdc -i docs/diagrams/knowledge-repositories.mmd -o docs/diagrams/knowledge-repositories.svg -b '#181a1b' -I knowledge-repositories
mmdc -i docs/diagrams/knowledge-repositories.mmd -o docs/diagrams/knowledge-repositories.png -b '#181a1b' -I knowledge-repositories -s 2
```

自定义浏览器配置用 `--puppeteerConfigFile`。提交前核对节点、连线、职责与状态，检查中文、边框和连线标签，以及图片链接和实际放大效果；图示验证不替代组件实现验收。
