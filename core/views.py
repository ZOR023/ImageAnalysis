import base64
import json
import sys
from io import BytesIO
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods,require_GET
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import render
from pathlib import Path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
# If needed, make sure imageanalysis root is importable
_IMAGE_ANALYSIS_ROOT = _PROJECT_ROOT / 'imageanalysis'
if _IMAGE_ANALYSIS_ROOT.exists() and str(_IMAGE_ANALYSIS_ROOT) not in sys.path:
    sys.path.insert(0, str(_IMAGE_ANALYSIS_ROOT))

# import UtilModules.imageanalysis.python_api.ImageSearchModule.ImageSearchWithLLM as AzureImageSearchWithLLM
import UtilModules.imageanalysis.python_api.ImageSearchModule.ImageSearchWithGemini as GeminiImageSearchWithLLM
import UtilModules.imageanalysis.python_api.PromptSuggestionModule.SuggestPrompts as SuggestPrompts
import UtilModules.imageanalysis.python_api.ImageAnalysisAppConfig.Confighelper as ImageConHP
from UtilModules.imageanalysis.python_api.UtilModules.logger_api import LogHandler
from UtilModules.imageanalysis.python_api import GlobalModelReference as GB
#--------------------Image Analysis Session Storage----------------------------


# @require_GET
# def image_analysis(request):
#     return render(
#         request,
#         ADMIN_DASHBOARD_TEMPLATE,
#         _build_context(request, 'image_analysis'),
#     )

@require_http_methods(["GET"])
def dashboard(request):
    return render(request, 'dashboard.html')

from PIL import Image
import imghdr
import io

def validate_image_file(image_file, max_size_mb=5):
    """Validate image file type, size, and integrity"""
    errors = []
    
    # 1. Check file size
    max_size = max_size_mb * 1024 * 1024
    if image_file.size > max_size:
        errors.append(f"File size exceeds {max_size_mb}MB limit")
    
    # 2. Check file type by extension
    filename = image_file.name.lower()
    valid_extensions = ['.jpg', '.jpeg', '.png', '.webp']
    if not any(filename.endswith(ext) for ext in valid_extensions):
        errors.append("Invalid file extension")
    
    # 3. Check MIME type
    allowed_mimes = ['image/jpeg', 'image/png', 'image/webp']
    if image_file.content_type not in allowed_mimes:
        errors.append(f"Invalid MIME type: {image_file.content_type}")
    
    # 4. Detect magic bytes (file signature)
    image_file.seek(0)
    header = image_file.read(12)
    image_file.seek(0)
    
    detected_type = imghdr.what(None, h=header)
    if detected_type not in ['jpeg', 'png', 'webp']:
        errors.append("File appears to be corrupted or not a valid image")
    
    # 5. Try to open image to verify integrity
    try:
        image_file.seek(0)
        img = Image.open(image_file)
        img.verify()
        image_file.seek(0)
    except Exception as e:
        errors.append(f"Image is corrupted or unreadable: {str(e)}")
    
    return errors

@csrf_exempt
@require_http_methods(["POST"])
def get_solution_by_image_processing(request):

    try:
        userid = request.session.get('windows_username') or 'anonymous'
        trace = LogHandler("Image analysis", userid=userid or 'anonymous')
        GB.logger = trace
        trace.log_message('info', "Starting new request to --getsolutionsbyimageprocessing--")

        image_data = request.FILES.get('imageanalysisfile')
        if not image_data:
            return JsonResponse({"errorMessage": "Please upload an image!"}, status=422)

        #  FILE VALIDATION
        validation_errors = validate_image_file(image_data, max_size_mb=5)
        if validation_errors:
            error_msg = "; ".join(validation_errors)
            trace.log_message('error', f"Image validation failed: {error_msg}")
            return JsonResponse({"errorMessage": error_msg}, status=400)

        image_bytes = BytesIO(image_data.read())
        base64_image = base64.b64encode(image_bytes.getvalue()).decode('utf-8')

        if not base64_image:
            trace.log_message('error', "No image uploaded")
            return JsonResponse({"errorMessage": "Please upload an image!"}, status=422)

        #  CLASSIFY IMAGE (NEW - Advanced Classification)
        trace.log_message('info', "Classifying image with advanced classifier...")
        classification_data = GeminiImageSearchWithLLM.classify_image(base64_image)
        
        if not classification_data:
            error_msg = "Failed to classify image. Please try again later."
            trace.log_message('error', error_msg)
            return JsonResponse({"errorMessage": error_msg}, status=500)
        
        trace.log_message('info', f"Classification result: {classification_data}")
        
        #  VALIDATE IMAGE CATEGORY
        if not GeminiImageSearchWithLLM.is_valid_image_category(classification_data):
            category = classification_data.get('category', 'UNKNOWN')
            quality = classification_data.get('quality', 'UNKNOWN')
            
            error_msg = (
                f"Image type not supported. Your image was classified as <b>'{category}'</b> <br> "
                f"Supported Images:<b> Architecture Diagrams, Flowcharts, "
                f"Sequence Diagrams, Network Diagrams, Data Models, UI Screenshots, "
                f"Tables, Charts, Code Snippets, Configuration Files, Documents, "
                f"Log Outputs, and Infographics.</b>"
            )
            trace.log_message('warning', error_msg)
            return JsonResponse({
                "errorMessage": error_msg, 
                "detected_category": category,
                "detected_quality": quality
            }, status=400)

        question = ""
        if 'imageanalysisprompt' in request.POST:
            question = json.loads(request.POST.get('imageanalysisprompt', '{}')).get('prompt', '')

        if not question:
            trace.log_message('info', f"Service: Azure (suggestion mode) - Category: {classification_data.get('category')}")
            
            #  NEW: Map new classification category to old prompt category
            new_category = classification_data.get('category', 'UNKNOWN')
            category_mapping = ImageConHP.get_prompts_config('category_mapping')
            
            if category_mapping and new_category in category_mapping:
                category_for_prompts = category_mapping[new_category]
                trace.log_message('info', f"Mapped '{new_category}' to '{category_for_prompts}'")
            else:
                # Fallback
                category_for_prompts = new_category.replace('_', ' ').lower()
                trace.log_message('warning', f"No mapping found for '{new_category}', using fallback")
            
            # Use the mapped category for prompt suggestions
            suggested_prompts = SuggestPrompts.suggest_prompts(category_for_prompts)
            trace.log_message('info', "Response returned successfully")
            return JsonResponse({
                "suggested_prompts": suggested_prompts,
                "classification": classification_data
            })

        trace.log_message('info', "Service: Azure (question-answer mode)")
        solutions = GeminiImageSearchWithLLM.search_solution_with_llm(base64_image, question)

        if not solutions:
            solutions = "The question is not related to the given image!"
        solutions = str(solutions).replace('<|im_end|>', '').replace('<|im_sep|>', '')
        trace.log_message('info', "Response returned successfully")
        return JsonResponse({
            "solution": solutions,
            "classification": classification_data  # Include classification metadata
        })
        
    except Exception as e:
        exc_type, exc_obj, exc_tb = sys.exc_info()
        msg = f"--/getsolutionsbyimageprocessing-- {e.__class__.__name__} -- line {exc_tb.tb_lineno} -- {str(e)}"
        trace.log_message('error', msg)
        return JsonResponse({"errorMessage": "Something went wrong. " + msg}, status=500)
