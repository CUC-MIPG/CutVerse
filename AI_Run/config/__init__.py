import yaml

def load_config(config_path="config/config.yaml"):
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    return config

app_config = load_config("config/config.yaml")

app_dev_config = load_config("config/config_dev.yaml")