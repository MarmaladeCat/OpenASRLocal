# OpenLocalASR 架构与设计

[English](architecture.md) | **简体中文**

服务专注于模型准备和推理；Portal 承担下游统一协议、账号、热词与配额。LocalASR 不依赖 Notes token，不打开用户桌面或麦克风。

## 源码分层

`src/openlocalasr/entrypoints` 负责 CLI、下载与启动；`api` 暴露 HTTP/WS；`application` 管理模型和会话；`domain` 定义模型与结果结构；`engines` 连接 FunASR 等引擎；`runtimes` 封装原生运行时；`processing` 处理音频/文本；`storage` 管理模型目录；`foundation` 放置产品内部基础设施。

模型权重在独立可写目录，运行环境与权重均不应写入安装资源。模型注册与当前激活模型是两件事：下载成功不等于加载成功，服务存活不等于 ready。

## 模型与会话

模型管理入口报告可用、安装与激活状态。切换是服务级操作，有活动会话时拒绝切换；单次识别指定的 model 必须与激活模型一致，不能把请求中的名称当作隐式下载指令。

WS 一个连接对应一个任务：run-task → task-started → PCM → finish-task → 稳定结果 → task-finished。HTTP 音频识别复用同一引擎与模型约束。预览和定稿语义由适配层转换，Portal 再统一为客户端 v1 账本，两层协议名称不可混用。

## 运行时与隔离

FunASR CPU 包提供经锁定和校验的 Python wheels；Windows 仍需要系统 VC++ 运行库，Linux 需要相应系统音频与 OpenMP 库。WeNet 原生构建是另一条显式工具链，固定源码提交及 LibTorch 依赖，不把其他产品解释器作为后备运行时。

业务接口使用 Bearer Key，健康查询公开。模型目录与下载缓存只由本服务管理。当前会话协议不提供个人热词注入，不能修改全局词表来模拟不同 Key 的私有热词。

## 验证边界

模拟引擎验证协议、资源回收和错误路径；真实模型验证定稿、准确率与 RTF；目标 OS/CPU 上的依赖安装和动态库加载单独验证。镜像构建或 wheel 下载成功不能替代推理测试。具体要求见 [测试约束](testing.zh-CN.md)，字段见 [API](API.zh-CN.md)。
