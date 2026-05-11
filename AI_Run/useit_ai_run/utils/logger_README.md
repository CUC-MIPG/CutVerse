# Logging Utility for Teachmode

This directory contains a centralized logging utility (`logger_utils.py`) for consistent logging across all Teachmode components.

## LoggerUtils

The `LoggerUtils` class provides a unified interface for logging across the Teachmode system, supporting:

- Logging JSON data
- Logging text content
- Logging LLM interactions (prompts and responses)
- Logging performance metrics
- Logging errors with context
- Logging debug images

## Basic Usage

```python
from marbot_run.utils.logger_utils import LoggerUtils

# Initialize with component name
logger = LoggerUtils(component_name="my_component")

# Log JSON data
logger.log_json(data={"key": "value"}, file_name="data.json")

# Log text
logger.log_text("Hello world", "output.log")


# Log performance
import time
start_time = time.time()
# ... do something ...
logger.log_performance("operation_name", start_time)

# Log error
try:
    # ... code that might raise an exception ...
    raise ValueError("Something went wrong")
except Exception as e:
    logger.log_error(e, context={"additional": "info"})

# Debug image
logger.log_debug_image(
    image_path="/path/to/original.png", 
    save_name="debug_image.png"
)
```

## Directory Structure

By default, logs are stored in the `./logs` directory, but you can specify a different location when initializing the logger:

```python
logger = LoggerUtils(log_dir="./custom_logs", component_name="my_component")
```

You can also organize logs into subdirectories:

```python
logger.log_json(data, "data.json", subdir="session_123")
```

## Timestamps

For automatically timestamping log files, set the `timestamped` parameter to `True`:

```python
logger.log_json(data, "data.json", timestamped=True)
# Creates: data_20220101-123045.json
```

## Console Logging

LoggerUtils also provides console logging through a Python logger. Use it as follows:

```python
logger.logger.info("Informational message")
logger.logger.warning("Warning message")
logger.logger.error("Error message")
```

## Migrating from Direct File Writes

When migrating from direct file writes to LoggerUtils:

1. Replace:
```python
with open(os.path.join(log_dir, "file.json"), "w") as f:
    json.dump(data, f, ensure_ascii=False, indent=4)
```

With:
```python
logger.log_json(data, "file.json", subdir=log_dir)
```

2. Replace:
```python
with open(os.path.join(log_dir, "file.log"), "w") as f:
    f.write(text)
```

With:
```python
logger.log_text(text, "file.log", subdir=log_dir)
```


## Benefits of Using LoggerUtils

1. **Consistency**: Ensures all components log in the same format
2. **Error Handling**: Built-in error handling for log operations
3. **Directory Management**: Automatically creates required directories
4. **Flexibility**: Supports various log formats and structures
5. **Performance Tracking**: Easy performance measurement
6. **Console Output**: Combined file and console logging 