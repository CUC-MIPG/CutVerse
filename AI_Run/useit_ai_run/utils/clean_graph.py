#!/usr/bin/env python3
"""
Post-process graph.json file to remove frontend-related keys from nodes.
Creates a cleaned copy while preserving the original file.
"""

import json
import shutil
from pathlib import Path

def remove_frontend_keys(data):
    """
    Remove frontend-related keys from nodes and edges in the graph data.
    
    Args:
        data: Dictionary containing the graph data
        
    Returns:
        Dictionary with frontend keys removed
    """

    parser_keys = {
        'detailed_steps',
        'trace_info',
        'model',
        'prompt_template',
        'prompt_config',
        # 'memory',
        # 'context',
        # 'vision'
    }

    # Frontend-related keys to remove from nodes
    node_frontend_keys = {
        # Position and layout related
        'position',
        'positionAbsolute', 
        'targetPosition',
        'sourcePosition',
        'width',
        'height',
        
        # Selection and UI state
        'selected',
        'selectable',
        'draggable',
        'extent',
        'zIndex',
        
        # Node data frontend keys
        'data.selected'  # selected within data object
    }
    
    # Frontend-related keys to remove from edges  
    edge_frontend_keys = {
        'zIndex'
    }
    
    # Create a deep copy to avoid modifying original
    cleaned_data = json.loads(json.dumps(data))
    
    # Process nodes
    if 'nodes' in cleaned_data:
        for node in cleaned_data['nodes']:
            # Remove top-level frontend keys
            for key in list(node.keys()):
                
                if key in node_frontend_keys:
                    del node[key]
                
            
            # Remove frontend keys from data object
            if 'data' in node:
                for key in list(node['data'].keys()):
                    if key == 'selected':
                        del node['data'][key]
                    
                    if key in parser_keys:
                        del node['data'][key]
    
    # Process edges
    if 'edges' in cleaned_data:
        for edge in cleaned_data['edges']:
            # Remove top-level frontend keys
            for key in list(edge.keys()):
                if key in edge_frontend_keys:
                    del edge[key]
    
    # Remove viewport (frontend view state)
    if 'viewport' in cleaned_data:
        del cleaned_data['viewport']
    
    return cleaned_data

def postprocess_graph_file(input_path, output_path=None, backup=True):
    """
    Post-process a graph.json file to remove frontend keys.
    
    Args:
        input_path: Path to the input graph.json file
        output_path: Path for the cleaned output file (optional)
        backup: Whether to create a backup of the original file
        
    Returns:
        Path to the cleaned file
    """
    input_path = Path(input_path)
    
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    
    # Create backup if requested
    if backup:
        backup_path = input_path.with_suffix('.json.backup')
        shutil.copy2(input_path, backup_path)
        print(f"Created backup: {backup_path}")
    
    # Determine output path
    if output_path is None:
        output_path = input_path.with_name(f"{input_path.stem}_cleaned{input_path.suffix}")
    else:
        output_path = Path(output_path)
    
    # Load and process the graph data
    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            graph_data = json.load(f)
        
        print(f"Loaded graph with {len(graph_data.get('nodes', []))} nodes and {len(graph_data.get('edges', []))} edges")
        
        # Remove frontend keys
        cleaned_data = remove_frontend_keys(graph_data)
        
        # Save cleaned data
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(cleaned_data, f, indent=2, ensure_ascii=False)
        
        print(f"Cleaned graph saved to: {output_path}")
        
        return output_path
        
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in input file: {e}")
    except Exception as e:
        raise RuntimeError(f"Error processing file: {e}")

def main():
    """Main function for command line usage."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Post-process graph.json to remove frontend keys')
    parser.add_argument('input_file', help='Path to input graph.json file')
    parser.add_argument('-o', '--output', help='Path for cleaned output file')
    parser.add_argument('--no-backup', action='store_true', help='Skip creating backup of original file')
    
    args = parser.parse_args()
    
    try:
        output_path = postprocess_graph_file(
            args.input_file, 
            args.output, 
            backup=not args.no_backup
        )
        print(f"✅ Successfully processed graph file: {output_path}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    # Example usage for the specific file
    input_file = "/home/ubuntu/workspace/gxw/AI_Run/test_space/_airun_test/gui_mcp_loop/graph.json"
    
    try:
        output_path = postprocess_graph_file(input_file)
        print(f"\n✅ Graph post-processing completed successfully!")
        print(f"📁 Original file: {input_file}")
        print(f"📁 Cleaned file: {output_path}")
        print(f"📁 Backup file: {input_file}.backup")
        
    except Exception as e:
        print(f"❌ Error processing graph file: {e}")
