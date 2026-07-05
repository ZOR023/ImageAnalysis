import yaml

with open(r'/Users/aatish/Work/GenAI /ImageAnalysis/UtilModules/imageanalysis/python_api/ImageAnalysisAppConfig/config.yaml') as f:
    data = yaml.load(f, Loader=yaml.FullLoader)

def get_config(key):
    value = data.get(key)
    return value

with open(r'/Users/aatish/Work/GenAI /ImageAnalysis/UtilModules/imageanalysis/python_api/ImageAnalysisAppConfig/prompts_config.yaml') as f:
    prompts_data = yaml.load(f, Loader=yaml.FullLoader)

def get_prompts_config(key):
    value = prompts_data.get(key)
    return value
