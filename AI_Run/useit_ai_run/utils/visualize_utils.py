import json
import ast
from PIL import Image
import matplotlib.pyplot as plt

def plot_action_vis(action, screenshot_path, action_vis_path):
    # load screenshot
    screenshot = Image.open(screenshot_path)
    plt.figure(figsize=(12, 7.5))
    plt.imshow(screenshot)
    
    # load action
    if isinstance(action, str):
        action_content = json.loads(action)
    else:
        action_content = action # Directly use the action dictionary if it's not a string
    try:
        if action_content['position']:
            x, y = ast.literal_eval(str(action_content['position']))
            plt.scatter(x, y, color='red', marker='x', s=100)
    except:
        pass
    plt.title(f"actor:{action_content}")
    plt.tight_layout()
    plt.savefig(action_vis_path)
    plt.close()
