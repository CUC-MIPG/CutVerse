# GraphManager to Supabase Migration Plan

## 概述

本文档制定了将现有基于文件系统的 `GraphManager` 完全迁移到 Supabase 数据库的详细计划。当前系统通过读取本地 `graph.json` 文件来管理工作流图结构，需要完全迁移到使用 Supabase 数据库中的 `workflows` 表存储工作流定义。

## 现状分析

### 当前实现 (`graph_manager.py`)

**核心功能：**
- 从本地 `graph.json` 文件加载图数据
- 构建节点字典、边列表和邻接表
- 提供图遍历和节点信息提取功能
- 支持里程碑节点和轨迹信息管理

**数据结构：**

```python
{
    "nodes": Dict[str, Dict[str, Any]],      # 节点ID -> 节点数据
    "edges": List[Dict[str, Any]],           # 边列表
    "adjacency_list": Dict[str, List[Dict]]  # 邻接表
}
```

**关键方法：**
- `_load_graph()` - 从文件加载图数据
- `get_ordered_nodes()` - 获取拓扑排序的节点列表
- `get_milestone_by_id()` - 获取特定里程碑节点
- `_traverse_from_node()` - 深度优先遍历

### 当前使用位置分析

通过代码分析，发现 GraphManager 主要在以下位置使用：

1. **app_utils.py:212-214** - 在 `get_or_create_flow_processor()` 中创建 GraphManager
2. **flow_processor.py:16** - FlowProcessor 依赖 GraphManager 作为构造参数
3. **node_handler_factory.py** - 间接通过 FlowProcessor 使用

### Supabase 配置

**环境变量（来自 config.yaml）：**

```yaml
SUPABASE_SERVICE_ROLE_KEY: "eyJhbGci..."
SUPABASE_URL: "https://lbckwfzqzhackdrqfmxk.supabase.co"
```

### 数据库表结构 (workflows 表)

```sql
workflows (
  id uuid PRIMARY KEY,
  owner_id uuid REFERENCES profiles(id),
  name text,
  version text,
  definition jsonb,  -- 核心：存储完整的图结构JSON
  is_public boolean,
  created_at timestamp,
  updated_at timestamp
)
```

## 迁移策略

### 阶段1: Supabase 客户端集成

**目标：** 在应用中集成 Supabase 客户端

**实现步骤：**

1. **创建 Supabase 客户端管理器**

```python
# useit_ai_run/database/supabase_client.py
from supabase import create_client, Client
from typing import Optional
import yaml

class SupabaseManager:
    _client: Optional[Client] = None
    
    @classmethod
    def initialize_from_config(cls, config: dict):
        """从配置字典初始化 Supabase 客户端"""
        url = config['SUPABASE_URL']
        key = config['SUPABASE_SERVICE_ROLE_KEY']
        cls._client = create_client(url, key)
    
    @classmethod
    def get_client(cls) -> Client:
        """获取 Supabase 客户端实例"""
        if cls._client is None:
            raise RuntimeError("Supabase client not initialized")
        return cls._client
```

2. **在应用启动时初始化 Supabase 客户端**

```python
# 在 app_utils.py 或主应用入口添加
from useit_ai_run.database.supabase_client import SupabaseManager
from config import app_config

# 应用启动时调用
SupabaseManager.initialize_from_config(app_config)
```

### 阶段2: GraphManager 重构

**目标：** 完全重构 GraphManager 使其从 Supabase 加载数据

**实现步骤：**

1. **重构 GraphManager 构造函数**

```python
class GraphManager:
    def __init__(self, workflow_id: str):
        """
        初始化 GraphManager，从 Supabase 加载工作流定义
        
        Args:
            workflow_id (str): 工作流 UUID
        """
        self.workflow_id = workflow_id
        self.logger = logger
        
        # Graph data structures
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges: List[Dict[str, Any]] = []
        self.adjacency_list: Dict[str, List[Dict[str, Any]]] = {}
        
        self._load_graph_from_supabase()
```

2. **实现数据库加载逻辑**

```python
def _load_graph_from_supabase(self):
    """从 Supabase 加载图数据"""
    try:
        supabase = SupabaseManager.get_client()
        response = supabase.table("workflows").select("definition").eq("id", self.workflow_id).execute()
        
        if not response.data:
            raise ValueError(f"Workflow with id {self.workflow_id} not found")
        
        graph_data = response.data[0]["definition"]
        
        # 构建节点字典
        for node_data in graph_data.get("nodes", []):
            self.nodes[node_data["id"]] = node_data
        
        # 构建边列表和邻接表  
        self.edges = graph_data.get("edges", [])
        for edge in self.edges:
            source_id = edge["source"]
            if source_id not in self.adjacency_list:
                self.adjacency_list[source_id] = []
            self.adjacency_list[source_id].append(edge)
            
    except Exception as e:
        self.logger.logger.error(f"Failed to load graph from Supabase: {e}")
        raise
```

### 阶段3: 调用代码更新

**目标：** 更新所有使用 GraphManager 的代码

**需要修改的文件：**

1. **app_utils.py** - 更新 `get_or_create_flow_processor()` 函数

```python
def get_or_create_flow_processor(
    task_id_to_flow_processor: Dict[str, FlowProcessor], 
    task_id: str, 
    workflow_id: str
) -> FlowProcessor:
    """获取或创建 FlowProcessor (移除 graph_dir_path 参数)"""
    if task_id in task_id_to_flow_processor:
        flow_processor = task_id_to_flow_processor[task_id]
    else:
        # 直接使用 workflow_id 创建 GraphManager
        graph_manager = GraphManager(workflow_id=workflow_id)
        flow_processor = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id=workflow_id,
        )
        task_id_to_flow_processor[task_id] = flow_processor
    return flow_processor
```

2. **移除验证函数中的目录检查**

```python
def validate_request_generate_action(data: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """验证请求数据 (移除 graph_database_dir 参数)"""
    for field in ['task_id', 'workflow_id', 'query', 'screenshot']:
        if field not in data:
            error_msg = f'Missing required field: {field}'
            return False, error_msg
    
    # TODO: 可选择添加数据库中 workflow_id 存在性验证
    return True, None

def validate_request_generate_action_from_checkpoint(data: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """验证检查点请求数据 (移除 graph_database_dir 参数)"""
    for field in ['task_id', 'workflow_id', 'node_id', 'query', 'screenshot']:
        if field not in data:
            error_msg = f'Missing required field: {field}'
            return False, error_msg
    
    # TODO: 验证 workflow_id 和 node_id 在数据库中的有效性
    return True, None
```

3. **更新调用这些函数的地方**

所有调用 `get_or_create_flow_processor` 的地方需要移除 `graph_dir_path` 参数。

### 阶段4: 数据迁移工具

**目标：** 创建工具将现有 graph.json 文件迁移到数据库

**实现步骤：**

1. **创建数据迁移脚本**

```python
# scripts/migrate_graphs_to_supabase.py
import json
import os
import uuid
from pathlib import Path
from useit_ai_run.database.supabase_client import SupabaseManager

class GraphMigrationTool:
    def __init__(self):
        self.supabase = SupabaseManager.get_client()
    
    def migrate_directory(self, graph_database_dir: str, default_owner_id: str):
        """迁移整个图数据库目录"""
        migration_results = []
        
        for workflow_dir in os.listdir(graph_database_dir):
            workflow_dir_path = os.path.join(graph_database_dir, workflow_dir)
            if os.path.isdir(workflow_dir_path):
                graph_file_path = os.path.join(workflow_dir_path, "graph.json")
                if os.path.exists(graph_file_path):
                    try:
                        workflow_id = self.migrate_single_file(
                            graph_file_path, 
                            workflow_dir,  # 使用目录名作为工作流名称
                            default_owner_id
                        )
                        migration_results.append({
                            "original_dir": workflow_dir,
                            "workflow_id": workflow_id,
                            "status": "success"
                        })
                    except Exception as e:
                        migration_results.append({
                            "original_dir": workflow_dir,
                            "status": "error", 
                            "error": str(e)
                        })
        
        return migration_results
    
    def migrate_single_file(self, graph_file_path: str, workflow_name: str, owner_id: str) -> str:
        """迁移单个图文件"""
        with open(graph_file_path, 'r', encoding='utf-8') as f:
            graph_definition = json.load(f)
        
        workflow_id = str(uuid.uuid4())
        
        workflow_data = {
            "id": workflow_id,
            "owner_id": owner_id,
            "name": workflow_name,
            "version": "1.0.0",
            "definition": graph_definition,
            "is_public": False
        }
        
        response = self.supabase.table("workflows").insert(workflow_data).execute()
        
        if response.data:
            return workflow_id
        else:
            raise Exception(f"Failed to insert workflow: {response}")
```

### 阶段5: 性能优化与缓存

**目标：** 优化数据库查询性能，确保正在运行的任务使用一致的workflow定义

**缓存策略：**
- 使用 `workflow_id + task_id` 的组合作为缓存键
- 这确保同一任务在30分钟内始终使用相同的workflow定义
- 新任务会获取最新的workflow定义，避免因用户修改workflow而导致的不一致性

**实现步骤：**

1. **增强的缓存机制**

```python
class GraphManager:
    # 类级别的缓存
    _cache: Dict[str, Dict[str, Any]] = {}
    _cache_timestamps: Dict[str, float] = {}
    _cache_ttl: float = 1800  # 30分钟TTL
    
    def __init__(self, workflow_id: str, task_id: Optional[str] = None):
        """
        初始化GraphManager
        
        Args:
            workflow_id (str): Supabase中workflow的UUID
            task_id (str, optional): 任务ID，确保运行中任务的一致性
        """
        self.workflow_id = workflow_id
        self.task_id = task_id
        # ...其他初始化代码
    
    def _load_graph_from_supabase(self):
        """
        增强的缓存逻辑：
        1. 如果有 task_id，使用 "workflow_id:task_id" 作为缓存键
        2. 如果缓存存在且未过期（30分钟），直接使用缓存
        3. 如果没有 task_id 或缓存过期，从数据库获取最新定义
        """
        current_time = time.time()
        
        # 生成缓存键
        if self.task_id:
            cache_key = f"{self.workflow_id}:{self.task_id}"
        else:
            cache_key = self.workflow_id
        
        # 检查缓存
        if (cache_key in self._cache and 
            cache_key in self._cache_timestamps and
            current_time - self._cache_timestamps[cache_key] < self._cache_ttl):
            
            # 从缓存加载
            cached_data = self._cache[cache_key]
            graph_data = cached_data["definition"]
        else:
            # 从数据库加载最新定义
            supabase = SupabaseManager.get_client()
            response = supabase.table("workflows").select("definition").eq("id", self.workflow_id).execute()
            graph_data = response.data[0]["definition"]
            
            # 缓存结果
            self._cache[cache_key] = {"definition": graph_data}
            self._cache_timestamps[cache_key] = current_time
        
        # 构建数据结构...
```

2. **缓存管理方法**

```python
@classmethod
def clear_workflow_cache(cls, workflow_id: str, task_id: Optional[str] = None):
    """清除特定workflow或task的缓存"""
    if task_id:
        cache_key = f"{workflow_id}:{task_id}"
        cls._cache.pop(cache_key, None)
        cls._cache_timestamps.pop(cache_key, None)
    else:
        # 清除该workflow的所有相关条目
        keys_to_remove = [key for key in cls._cache.keys() if key.startswith(workflow_id)]
        for key in keys_to_remove:
            cls._cache.pop(key, None)
            cls._cache_timestamps.pop(key, None)

@classmethod
def clear_task_cache(cls, task_id: str):
    """清除特定task的缓存条目"""
    keys_to_remove = [key for key in cls._cache.keys() if key.endswith(f":{task_id}")]
    for key in keys_to_remove:
        cls._cache.pop(key, None)
        cls._cache_timestamps.pop(key, None)

@classmethod
def get_cache_stats(cls) -> Dict[str, Any]:
    """获取缓存统计信息"""
    current_time = time.time()
    valid_entries = sum(1 for ts in cls._cache_timestamps.values() 
                       if current_time - ts < cls._cache_ttl)
    task_specific_entries = sum(1 for key in cls._cache.keys() if ":" in key)
    
    return {
        "total_entries": len(cls._cache),
        "valid_entries": valid_entries,
        "expired_entries": len(cls._cache) - valid_entries,
        "task_specific_entries": task_specific_entries,
        "workflow_only_entries": len(cls._cache) - task_specific_entries,
        "cache_ttl_seconds": cls._cache_ttl
    }
```

2. **数据库索引优化**

```sql
-- 为常用查询创建索引
CREATE INDEX idx_workflows_owner_id ON workflows(owner_id);
CREATE INDEX idx_workflows_name ON workflows(name);
CREATE INDEX idx_workflows_is_public ON workflows(is_public);
```

## 风险评估与缓解策略

### 主要风险

1. **数据完整性风险**
   - **风险：** 迁移过程中数据丢失或损坏
   - **缓解：** 实施全量备份和逐个验证机制

2. **性能风险**
   - **风险：** 数据库查询性能不如文件读取
   - **缓解：** 实施本地缓存和连接池优化

3. **接口破坏风险**
   - **风险：** GraphManager 构造函数变更破坏现有代码
   - **缓解：** 一次性更新所有调用代码，确保同步部署

4. **网络依赖风险**
   - **风险：** 网络问题导致服务不可用
   - **缓解：** 实施本地缓存和错误重试机制

### 回滚计划

1. **数据回滚：** 保留原始 graph.json 文件作为备份
2. **代码回滚：** 维护迁移前代码分支，支持快速回滚
3. **服务回滚：** 准备原始版本的快速部署脚本

## 测试策略

### 单元测试

- 测试 SupabaseManager 的客户端管理功能
- 测试 GraphManager 的数据库加载逻辑
- 测试数据序列化/反序列化的正确性
- 测试错误处理和异常情况

### 集成测试

- 测试完整的图加载和遍历流程
- 测试迁移前后图数据的一致性
- 测试缓存机制的正确性
- 测试并发访问的安全性

### 性能测试

- 对比文件读取和数据库查询的性能差异
- 测试大规模图数据的处理性能
- 测试缓存效果和内存使用情况

## 实施时间线

| 阶段 | 预计工期 | 主要交付物 |
|------|----------|------------|
| 阶段1 | 1天 | Supabase 客户端管理器 |
| 阶段2 | 2天 | 重构的 GraphManager |
| 阶段3 | 2天 | 所有调用代码更新 |
| 阶段4 | 2天 | 数据迁移工具 + 数据迁移 |
| 阶段5 | 2天 | 性能优化和缓存 |
| **总计** | **9天** | 完整的数据库迁移方案 |

## 迁移执行计划

### 预迁移准备

1. **备份现有数据**
   - 完整备份 `graph_database_dir` 目录
   - 记录所有现有 workflow 列表

2. **环境准备**
   - 确认 Supabase 数据库连接正常
   - 验证 `workflows` 表结构正确
   - 安装必要的 Python 依赖：`pip install supabase`

### 迁移步骤

1. **数据迁移（停机维护）**
   - 停止 AI Run 服务
   - 运行数据迁移脚本
   - 验证迁移数据完整性

2. **代码部署**
   - 部署新版本代码
   - 更新配置文件
   - 启动服务并验证功能

3. **功能验证**
   - 测试基本工作流加载功能
   - 验证图遍历和节点查询功能
   - 检查性能指标

## 成功标准

1. **功能完整性：** 所有现有 GraphManager 功能正常工作
2. **数据一致性：** 迁移后的数据与原始文件 100% 一致
3. **性能要求：** 数据库查询性能不低于文件读取的 90%
4. **稳定性：** 系统连续运行 24 小时无错误
5. **可维护性：** 代码结构清晰，便于后续扩展

## 后续优化方向

1. **分布式缓存：** 引入 Redis 等缓存系统支持多实例共享
2. **读写分离：** 支持工作流定义的创建和更新操作
3. **版本控制：** 支持工作流定义的版本管理和回滚
4. **权限控制：** 集成细粒度的访问控制
5. **监控告警：** 添加数据库连接和查询性能监控