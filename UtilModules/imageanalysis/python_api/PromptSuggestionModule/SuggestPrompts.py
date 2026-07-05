# import AppConfig.Confighelper as ConHP
import UtilModules.imageanalysis.python_api.ImageAnalysisAppConfig.Confighelper as ConHP
import re
import sys 
import UtilModules.imageanalysis.python_api.GlobalModelReference as GB

def extract_text(input_string):
    pattern = re.compile('[a-zA-Z\s]+')
    matches = pattern.findall(input_string)
    result_text = ' '.join(matches)
    return result_text.strip()


def suggest_prompts(input_string):
    if GB.logger:
        trace=GB.logger
    try:
        input_string = extract_text(input_string)
        image_types_list = ConHP.get_prompts_config('image_types')
        output_prompt_list = '<p>Image Category : ' + input_string + '</p><div class="imageprompts">'
        if (input_string.lower()) in image_types_list:
            if 'architectural diagram' in input_string.lower():
                for item in ConHP.get_prompts_config('architectural_diagram_prompts'):
                    output_prompt_list = output_prompt_list + '<span class="grid-option">' + item['prompt'] + '</span>'
            elif 'functional flow diagram' in input_string.lower():
                for item in ConHP.get_prompts_config('functional_flow_diagram_prompts'):
                    output_prompt_list = output_prompt_list + '<span class="grid-option">' + item['prompt'] + '</span>'
            elif 'process flow diagram' in input_string.lower():
                for item in ConHP.get_prompts_config('process_flow_diagram_prompts'):
                    output_prompt_list = output_prompt_list + '<span class="grid-option">' + item['prompt'] + '</span>'
            elif 'application screen' in input_string.lower():
                for item in ConHP.get_prompts_config('application_screen_prompts'):
                    output_prompt_list = output_prompt_list + '<span class="grid-option">' + item['prompt'] + '</span>'
            else:
                for item in ConHP.get_prompts_config('generic_image_prompts'):
                    output_prompt_list = output_prompt_list + '<span class="grid-option">' + item['prompt'] + '</span>'
                # output_prompt_list=''    
        else:
            for item in ConHP.get_prompts_config('generic_image_prompts'):
                output_prompt_list = output_prompt_list + '<span class="grid-option">' + item['prompt'] + '</span>'
        output_prompt_list = output_prompt_list + '</div>'
        return output_prompt_list
    except Exception as e :
        exc_type, exc_obj, exc_tb = sys.exc_info()
        Msg = str('--suggest_prompts--' + e.__class__.__name__ + '--' + str(
            exc_tb.tb_lineno) + '--' + str(
            e.args[0]) + '\n')
        print(Msg)
        trace.log_message('error', Msg)