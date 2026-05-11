from typing import Dict, Type, Optional
import traceback

from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.flowlogic_planner import FlowLogicPlanner
from useit_ai_run.workflow_management.flow_processor import FlowProcessor

from useit_ai_run.node_handler import (
    BaseNodeHandler,
    StartNodeHandler,
    EndNodeHandler,
    LoopNodeHandler,
    LoopStartNodeHandler,
    LoopEndNodeHandler,
    IfElseNodeHandler,
    # ToolsNodeHandler,
    # MCPNodeHandler,  # DEPRECATED - MCP functionality removed
    HumanInTheLoopNodeHandler,
)


class NodeHandlerFactory:
    """Factory class for creating node handlers based on node type"""
    
    # Mapping from node type to handler class
    HANDLER_MAP: Dict[str, Type[BaseNodeHandler]] = {
        "start": StartNodeHandler,
        "end": EndNodeHandler,

        "loop": LoopNodeHandler,
        "loop-start": LoopStartNodeHandler,
        "loop-end": LoopEndNodeHandler,
        
        "if-else": IfElseNodeHandler,
        # MCP - DEPRECATED
        # "mcp": MCPNodeHandler,
        # Human-in-the-loop check node
        "human-in-the-loop": HumanInTheLoopNodeHandler,
    }
    
    @classmethod
    def create_handler(
        cls,
        node_type: str,
        logger,
        graph_manager,
        workflow_id: str,
        logging_dir: str,
    ) -> BaseNodeHandler:
        """
        Create a handler for the given node type
        
        Args:
            node_type: The type of node to create a handler for
            logger: Logger instance
            graph_manager: GraphManager instance
            workflow_id: Current procedure ID
            logging_dir: Directory for logging
            
        Returns:
            An instance of the appropriate handler class
        """
        handler_class = cls.HANDLER_MAP.get(node_type)
        
        if not handler_class:
            raise ValueError(f"Unsupported node type: {node_type}")
        
        return handler_class(
            logger=logger,
            graph_manager=graph_manager,
            workflow_id=workflow_id,
            logging_dir=logging_dir,
        )
    
    @classmethod
    def get_supported_node_types(cls) -> list:
        """Get list of supported node types"""
        return list(cls.HANDLER_MAP.keys())
    
    @classmethod
    def is_supported_node_type(cls, node_type: str) -> bool:
        """Check if a node type is supported"""
        return node_type in cls.HANDLER_MAP



def handle_node_with_factory(
    flow_processor: FlowProcessor,
    vlm_flowlogic_planner: FlowLogicPlanner,
    current_node_type: str,
    current_node_dict: Dict,
    current_node_state: Dict,
    screenshot_path: str,
    query: str,
    history_md: Optional[str],
    log_folder: str,
    **kwargs,
) -> Dict:
    """
    Handle (run) a node using the NodeHandlerFactory pattern.
    """
    # Create node handler on the fly
    node_handler = NodeHandlerFactory.create_handler(
        node_type=current_node_type,
        logger=flow_processor.logger,
        graph_manager=flow_processor.graph_manager,
        workflow_id=flow_processor.workflow_id,
        logging_dir=log_folder,
    )
    
    # Execute the node_handler
    handler_result = node_handler.handle(
        planner=vlm_flowlogic_planner,
        current_node=current_node_dict,
        current_state=current_node_state,
        screenshot_path=screenshot_path,
        query=query,
        history_md=history_md,
        **kwargs,
    )
    
    return handler_result
