# 02. File Explorer - 产品需求文档

**小组**: File Explorer Team  
**涉及模块**:
- Frontend: `FileExplorer`
- Backend: File System API, Sandbox Manager, RAG Service

## 1. 概述
本小组负责连接本地与远程环境的数据桥梁。Agent 产生的所有产物（文本文件，图片，视频，音频等）都需要通过此模块进行管理和流转。同时，本模块还负责多源数据的 RAG（检索增强生成）能力，为 Agent 提供丰富的上下文支持。

---

## 2. 核心功能

### 2.1 远程文件浏览
*   **UI 组件**: `FileExplorer.tsx`
    *   树形结构展示远程目录。
    *   支持右键菜单：下载、删除、重命名。
    *   实时刷新：当 Agent 生成新文件时，UI 需自动高亮更新。

### 2.2 双向文件传输
*   **Upload (Context Injection)**:
    *   用户将本地的 PDF/Excel 拖入，自动上传至远程沙箱的 `inputs/` 目录。
    *   支持大文件分片上传。
*   **Download (Artifacts Retrieval)**:
    *   用户点击下载远程的文件到本地。
    *   支持批量打包下载 (Zip)。

### 2.3 文件预览与处理
*   **快速预览**:
    *   图片/文本：直接在前端弹窗预览。
    *   DWG/Excel：调用 Agent Desktop 里的应用打开，通过屏幕流查看。

---

## 3. 安全与隔离
*   **沙箱路径**:
    *   Root: `/workspace/sessions/{session_id}/`
    *   禁止访问系统关键目录 (C:\Windows, /etc)。
*   **临时文件清理**: 任务结束后自动清理中间过程文件。

---

## 4. RAG 支持

本模块提供三种 RAG 数据源，为 Agent 提供多层次的知识检索能力。

### 4.1 Runtime RAG（运行时数据）

运行时动态收集的数据，具有**会话级生命周期**，随任务结束可选择保留或清理。

#### 4.1.1 Web Downloaded Data（网络下载数据）
*   **数据来源**:
    *   Agent 从网页爬取/下载的内容（HTML、JSON、CSV）
    *   API 请求返回的数据
    *   在线文档（Google Docs、Notion 导出等）
*   **处理流程**:
    1. 下载完成后自动触发解析（提取文本/结构化数据）
    2. 生成 embedding 并存入向量数据库
    3. 标记来源 URL 和时间戳，支持溯源
*   **存储路径**: `/workspace/sessions/{session_id}/runtime/downloads/`

#### 4.1.2 Computer Use Screenshots（屏幕截图）
*   **数据来源**:
    *   Agent 执行 Computer Use 时的屏幕截图
    *   关键操作节点的自动截图（点击前/后、表单填写等）
    *   错误发生时的现场截图
*   **处理流程**:
    1. 截图自动调用 Vision Model 提取图像内容描述
    2. OCR 识别截图中的文字信息
    3. 生成图文联合 embedding
    4. 关联操作上下文（时间戳、动作类型、目标元素）
*   **存储路径**: `/workspace/sessions/{session_id}/runtime/screenshots/`
*   **索引策略**:
    *   按时间线索引，支持"回放"式检索
    *   按操作类型分类（浏览、输入、点击、错误）
    *   支持图像相似度检索

#### 4.1.3 Agent Generated Artifacts（Agent生成产物）
*   **数据来源**:
    *   Agent 生成的文档、代码、图表
    *   中间计算结果和临时文件
*   **处理流程**:
    1. 实时监控 `/workspace/sessions/{session_id}/outputs/`
    2. 新文件自动解析并建立索引
    3. 支持增量更新（文件修改时重新索引）

### 4.2 External Dataset RAG（外部数据集）

用户或组织预先准备的知识库，具有**持久化生命周期**，跨会话共享。

#### 4.2.1 数据集类型
| 类型 | 说明 | 示例 |
|------|------|------|
| **文档库** | 企业内部文档、技术手册 | AutoCAD 用户手册、设计规范 |
| **代码库** | 代码仓库、API 文档 | 公司代码模板、SDK 文档 |
| **设计资产** | CAD 图纸、设计模板 | 标准件库、历史项目图纸 |
| **领域知识** | 行业标准、法规文档 | GB 国标、行业规范 |

#### 4.2.2 数据集管理
*   **创建与导入**:
    *   支持批量上传文件创建数据集
    *   支持从云存储导入（S3、OSS、OneDrive）
    *   支持关联 Git 仓库自动同步
*   **权限控制**:
    *   私有数据集：仅创建者可用
    *   组织数据集：团队成员共享
    *   公开数据集：所有用户可用
*   **版本管理**:
    *   支持数据集版本控制
    *   支持增量更新，无需全量重建索引

#### 4.2.3 存储路径
*   用户级: `/datasets/users/{user_id}/{dataset_name}/`
*   组织级: `/datasets/orgs/{org_id}/{dataset_name}/`

### 4.3 RAG 检索策略

#### 4.3.1 多源联合检索
```
Query → [Runtime RAG] + [External Dataset RAG] → Rerank → Top-K Results
```
*   支持设置数据源权重
*   支持指定仅检索特定数据源
*   结果去重与融合排序

#### 4.3.2 检索增强
*   **Hybrid Search**: 向量检索 + 关键词检索混合
*   **Contextual Retrieval**: 根据当前任务上下文动态调整检索策略
*   **Multi-Modal Search**: 支持图文混合检索（适用于 Screenshots）

---

## 5. 接口规范

### 5.1 文件系统 API
| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/fs/list?path=/` | 列出目录内容 |
| POST | `/fs/upload` | 上传文件 |
| GET | `/fs/download?path=xxx` | 下载文件流 |
| DELETE | `/fs/delete?path=xxx` | 删除文件 |
| POST | `/fs/rename` | 重命名文件 |

### 5.2 RAG API
| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/rag/query` | 执行 RAG 检索 |
| POST | `/rag/index` | 手动触发索引 |
| GET | `/rag/sources` | 获取可用数据源列表 |
| POST | `/rag/datasets` | 创建外部数据集 |
| PUT | `/rag/datasets/{id}` | 更新数据集 |
| DELETE | `/rag/datasets/{id}` | 删除数据集 |
| GET | `/rag/runtime/screenshots` | 获取运行时截图列表 |
| GET | `/rag/runtime/downloads` | 获取运行时下载文件列表 |

### 5.3 RAG Query 请求示例
```json
{
  "query": "如何设置 AutoCAD 图层属性？",
  "sources": {
    "runtime": {
      "enabled": true,
      "include": ["screenshots", "downloads", "artifacts"]
    },
    "external": {
      "enabled": true,
      "datasets": ["autocad-manual", "company-standards"]
    }
  },
  "top_k": 5,
  "rerank": true
}
```

---

## 6. 技术架构

```
┌─────────────────────────────────────────────────────────────┐
│                      File Explorer UI                        │
├─────────────────────────────────────────────────────────────┤
│  File Browser  │  Upload/Download  │  RAG Search Panel      │
└───────┬────────┴────────┬──────────┴──────────┬─────────────┘
        │                 │                      │
        ▼                 ▼                      ▼
┌───────────────────────────────────────────────────────────┐
│                      Backend API Gateway                    │
├─────────────┬───────────────────┬─────────────────────────┤
│   FS API    │    Upload API     │        RAG API          │
└──────┬──────┴─────────┬─────────┴────────────┬────────────┘
       │                │                       │
       ▼                ▼                       ▼
┌────────────┐  ┌──────────────┐  ┌─────────────────────────┐
│  Sandbox   │  │  File Store  │  │      RAG Service        │
│  Manager   │  │   (MinIO)    │  │  ┌─────────────────────┐│
└────────────┘  └──────────────┘  │  │  Vector DB (Milvus) ││
                                   │  ├─────────────────────┤│
                                   │  │  Embedding Service  ││
                                   │  ├─────────────────────┤│
                                   │  │  Vision Model (OCR) ││
                                   │  └─────────────────────┘│
                                   └─────────────────────────┘
```

---

## 7. 里程碑

| 阶段 | 内容 | 预计周期 |
|------|------|----------|
| P0 | 基础文件浏览与传输 | Week 1-2 |
| P1 | Runtime RAG - Downloads & Artifacts | Week 3-4 |
| P2 | Runtime RAG - Screenshots (Vision) | Week 5-6 |
| P3 | External Dataset RAG | Week 7-8 |
| P4 | 多源联合检索与优化 | Week 9-10 |



# 目录：指定目录。
每次新建一个project，都生成一个独立的文件夹：里边存放project相关的内容。用户可以通过拖拽等方式，上传文件到project root里。
使用S3同步到服务器。

# 与虚拟机的文件共享


# 本地的数据和服务器的同步 (收费的点，Pro > 500m的项目存储空间)
怎么统计一下

# RAG 
用户会写一个.useitignore
过滤文件夹
过滤文件类型


