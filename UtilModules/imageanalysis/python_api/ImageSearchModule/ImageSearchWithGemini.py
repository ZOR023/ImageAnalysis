import base64
import io
import sys
import json
from dotenv import load_dotenv
from PIL import Image

import UtilModules.imageanalysis.python_api.ImageAnalysisAppConfig.Confighelper as ConHP
import UtilModules.imageanalysis.python_api.GlobalModelReference as GB

try:
    import google.generativeai as genai
except ImportError:
    genai = None

load_dotenv()

if genai is not None:
    genai.configure(api_key=ConHP.get_config("gemini_api_key"))
    model = genai.GenerativeModel(
        model_name=ConHP.get_config("gemini_model"),
        system_instruction=ConHP.get_config("gemini_system_instruction")
    )
else:
    model = None

# to send the image to Ai and ask a questions about it 
def Get_Image_Multi_Model_Response(prompt_text: str, b64: str, max_tokens_value: int = 1500) -> str:
    """
    Makes API call to Gemini with image and text prompt.
    
    Args:
        prompt_text: The prompt text to send
        b64: Base64 encoded image
        max_tokens_value: Maximum tokens for response
        
    Returns:
        The response content as a string
    """
    try:
        if model is None:
            raise RuntimeError("Gemini model not initialized. Check api_key and gemini_model in config.")
        
        # Convert base64 to PIL Image
        image_bytes = base64.b64decode(b64)
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        
        # Call Gemini with image and prompt
        response = model.generate_content(
            [prompt_text, image],
            generation_config={
                "temperature": ConHP.get_config("gemini_temperature"),
                "max_output_tokens": max_tokens_value,
            },
        )
        
        result = response.text.strip() if hasattr(response, "text") else str(response).strip()
        return result
    except Exception as e:
        print(f"Error in Get_Image_Multi_Model_Response: {e}")
        raise


def classify_image(base64_image: str) -> dict:
    """
    Classifies the uploaded image into one of the predefined categories using Gemini.
    
    Args:
        base64_image: Base64 encoded image
        
    Returns:
        Dictionary with keys: 'category', 'domain', 'quality' or None on error
    """
    trace = GB.logger if GB.logger else None
    
    try:
        # Try to get advanced prompt for JSON response
        prompt = ConHP.get_prompts_config('image_classification_prompt')
        if not prompt:
            # Fallback to simple classification prompt
            prompt = ConHP.get_config('genprompt')
        
        response_text = Get_Image_Multi_Model_Response(prompt, base64_image, 1000)
        
        if trace:
            trace.log_message('info', f"Raw Gemini Response: {response_text}")
        
        # Clean up response - remove markdown formatting
        response_text = response_text.strip()
        
        # Remove markdown code blocks
        if response_text.startswith('```'):
            parts = response_text.split('```')
            response_text = parts[1] if len(parts) > 1 else response_text
        
        # Remove json label if present
        if response_text.startswith('json'):
            response_text = response_text[4:].strip()
        
        response_text = response_text.strip()
        
        if trace:
            trace.log_message('info', f"Cleaned Response: {response_text}")
        
        # Try to parse as JSON
        classification_data = None
        try:
            classification_data = json.loads(response_text)
            if trace:
                trace.log_message('info', f"Successfully parsed JSON: {classification_data}")
        except json.JSONDecodeError as je:
            if trace:
                trace.log_message('warning', f"JSON parsing failed, treating as plain text response: {response_text}")
            
            # If JSON parsing fails, try to extract category from plain text response
            # Map common responses to structured format
            response_upper = response_text.upper()
            
            if 'ARCHITECTURE' in response_upper:
                category = 'ARCHITECTURE_DIAGRAM'
            elif 'FLOW' in response_upper or 'FLOWCHART' in response_upper:
                category = 'FLOWCHART'
            elif 'SEQUENCE' in response_upper:
                category = 'SEQUENCE_DIAGRAM'
            elif 'NETWORK' in response_upper:
                category = 'NETWORK_DIAGRAM'
            elif 'DATA' in response_upper or 'MODEL' in response_upper:
                category = 'DATA_MODEL'
            elif 'UI' in response_upper or 'SCREEN' in response_upper or 'SCREENSHOT' in response_upper:
                category = 'UI_SCREENSHOT'
            elif 'TABLE' in response_upper:
                category = 'TABLE'
            elif 'CHART' in response_upper or 'GRAPH' in response_upper:
                category = 'CHART'
            elif 'CODE' in response_upper:
                category = 'CODE_SNIPPET'
            elif 'CONFIG' in response_upper:
                category = 'CONFIGURATION'
            elif 'DOCUMENT' in response_upper or 'PAGE' in response_upper:
                category = 'DOCUMENT_PAGE'
            elif 'LOG' in response_upper:
                category = 'LOG_OUTPUT'
            elif 'INFO' in response_upper or 'GRAPHIC' in response_upper:
                category = 'INFOGRAPHIC'
            else:
                category = response_text  # Use raw response as fallback
            
            classification_data = {
                "category": category,
                "domain": "GENERAL",
                "quality": "MEDIUM"
            }
            if trace:
                trace.log_message('info', f"Created dict from text: {classification_data}")
        
        # Ensure all required fields exist
        if classification_data:
            if 'category' not in classification_data or not classification_data['category']:
                classification_data['category'] = 'UNKNOWN'
            if 'domain' not in classification_data:
                classification_data['domain'] = 'GENERAL'
            if 'quality' not in classification_data:
                classification_data['quality'] = 'MEDIUM'
            
            if trace:
                trace.log_message('info', f"Final Classification: {classification_data}")
            
            return classification_data
        
        return None
        
    except Exception as e:
        print(f"Error in classify_image: {e}")
        exc_type, exc_obj, exc_tb = sys.exc_info()
        if trace:
            msg = f"--classify_image-- {e.__class__.__name__} -- line {exc_tb.tb_lineno} -- {str(e)}"
            trace.log_message('error', msg)
        return None
    

def is_valid_image_category(classification_data: dict) -> bool:
    """
    Validates if the classification result is acceptable.
    
    Args:
        classification_data: Dictionary returned from classify_image()
                             Expected: {"category": str, "domain": str, "quality": str}
        
    Returns:
        True if valid, False otherwise
    """
    if not classification_data or not isinstance(classification_data, dict):
        return False
    
    # Extract category
    category = classification_data.get('category', '').upper()
    quality = classification_data.get('quality', 'LOW').upper()
    
    # Reject if UNKNOWN
    if category == 'UNKNOWN':
        return False
    
    # Reject if very low quality
    if quality == 'LOW':
        return False
    
    # List of valid categories we support
    valid_categories = [
        'ARCHITECTURE_DIAGRAM',
        'FLOWCHART',
        'SEQUENCE_DIAGRAM',
        'NETWORK_DIAGRAM',
        'DATA_MODEL',
        'UI_SCREENSHOT',
        'TABLE',
        'CHART',
        'CODE_SNIPPET',
        'CONFIGURATION',
        'DOCUMENT_PAGE',
        'LOG_OUTPUT',
        'INFOGRAPHIC',
        'MIXED_CONTENT'
    ]
    
    # Check if category is in valid list
    if category in valid_categories:
        return True
    
    return False


def search_solution_with_llm(base64_image, question):
    """
    Sends an image and question to Gemini and returns the response.
    
    Args:
        base64_image: Base64 encoded image
        question: The question to ask about the image
        
    Returns:
        Response text or error message list
    """
    try:
        if GB.logger:
            trace = GB.logger
        else:
            trace = None
        
        if model is None:
            return ["Gemini model not initialized. Check api_key and gemini_model in config."]
        
        if trace:
            trace.log_message('info', "Question>>> " + str(question))
        
        # Convert base64 to PIL Image
        image_bytes = base64.b64decode(base64_image)
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        
        # Call Gemini
        response = model.generate_content(
            [question, image],
            generation_config={
                "temperature": ConHP.get_config("gemini_temperature"),
                "max_output_tokens": ConHP.get_config("gemini_max_output_tokens"),
            },
        )
        
        sol = response.text if hasattr(response, "text") else str(response)
        sol = sol.replace('\n', '<br>').replace('\\n', '<p>')
        
        if trace:
            trace.log_message('info', "Response returned successfully")
        
        return sol
        
    except Exception as e:
        print(e)
        exc_type, exc_obj, exc_tb = sys.exc_info()
        Msg = str('--search_solutions_with_llm--' + e.__class__.__name__ + '--' + str(
            exc_tb.tb_lineno) + '--' + str(e.args[0]) + '\n')
        
        if GB.logger:
            trace = GB.logger
            trace.log_message('error', Msg)
        
        return "Gemini service is down. Please try again later"
