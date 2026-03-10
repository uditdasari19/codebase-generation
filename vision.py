import os
import time
import base64
import io
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from models import count_tokens, call_llm

import cv2
from PIL import Image, ImageSequence
from mistralai import Mistral
from mistralai.models import OCRResponse

# Initialize the Mistral client with your API key.
api_key = os.environ["MISTRAL_API_KEY"]
client = Mistral(api_key=api_key)

def process_single_ocr(source, model="mistral-ocr-latest", include_image_base64=True, max_retries=3):
    """
    Process OCR for a single document or image.
    
    Args:
        source (str): URL or local file path for the PDF/image.
        model (str): The OCR model to use.
        include_image_base64 (bool): Whether to include the base64 encoded image in the response.
        max_retries (int): Maximum number of retry attempts on error.
        
    Returns:
        The OCR response from the Mistral API, or an error dictionary if processing fails.
    """
    attempt = 0
    while attempt < max_retries:
        try:
            # If the source is a URL.
            if source.lower().startswith("http"):
                # If the URL ends with .pdf, treat it as a PDF.
                if source.lower().endswith(".pdf"):
                    doc = {"type": "document_url", "document_url": source}
                else:
                    doc = {"type": "image_url", "image_url": source}
                response = client.ocr.process(
                    model=model,
                    document=doc,
                    include_image_base64=include_image_base64
                )
            else:
                # Otherwise assume it's a local file.
                file_name = os.path.basename(source)
                # Upload the file for OCR processing.
                with open(source, "rb") as f:
                    uploaded_file = client.files.upload(
                        file={"file_name": file_name, "content": f},
                        purpose="ocr"
                    )
                # Retrieve a signed URL for the uploaded file.
                signed_url = client.files.get_signed_url(file_id=uploaded_file.id)
                # Determine the document type based on file extension.
                if file_name.lower().endswith(".pdf"):
                    doc = {"type": "document_url", "document_url": signed_url.url}
                else:
                    doc = {"type": "image_url", "image_url": signed_url.url}
                response = client.ocr.process(
                    model=model,
                    document=doc,
                    include_image_base64=include_image_base64
                )
            
            # If we requested base64 images, prepend the data URI scheme for each image
            if include_image_base64 and "pages" in response:
                for page in response["pages"]:
                    for image in page.get("images", []):
                        if "image_base64" in image:
                            image["image_base64"] = f"data:image/jpeg;base64,{image['image_base64']}"
            
            return response

        except Exception as e:
            attempt += 1
            print(f"Error processing {source}: {e}. Retrying in 60 seconds (Attempt {attempt}/{max_retries})...")
            time.sleep(60)
    return {"error": f"Failed to process {source} after {max_retries} attempts."}

def process_ocr_concurrently(sources, model="mistral-ocr-latest", include_image_base64=False, max_retries=3):
    """
    Processes a list of PDFs/images concurrently and returns OCR results in the same order as the input list.
    
    Args:
        sources (list or str): A single source or a list of sources (URLs or local file paths).
        model (str): The OCR model to use.
        include_image_base64 (bool): Whether to include base64 encoded images in the response (for PDFs).
        max_retries (int): Maximum number of retry attempts per file.
    
    Returns:
        List of OCR responses, ordered corresponding to the input sources.
    """
    # If a single source is provided, convert it to a list.
    if not isinstance(sources, list):
        sources = [sources]
    
    results = [None] * len(sources)  # Prepare a list to store results in the same order.
    
    # Use ThreadPoolExecutor to process sources concurrently.
    with ThreadPoolExecutor(max_workers=len(sources)) as executor:
        future_to_index = {}
        for idx, source in enumerate(sources):
            future = executor.submit(
                process_single_ocr,
                source,
                model=model,
                include_image_base64=include_image_base64,
                max_retries=max_retries
            )
            future_to_index[future] = idx
        
        # As each future completes, assign its result to the correct index.
        for future in as_completed(future_to_index):
            idx = future_to_index[future]
            try:
                results[idx] = future.result()
            except Exception as e:
                results[idx] = {"error": str(e)}
    
    return results

MODEL = "pixtral-12b-2409"

# Allowed image extensions for static images
ALLOWED_IMAGE_EXTENSIONS = [".png", ".jpeg", ".jpg", ".webp"]

def process_image(image_data, is_base64=False):
    """
    Processes a single static image.
    
    Args:
        image_data (str): If is_base64 is False, this is assumed to be an image URL.
                          If True, it is a base64-encoded JPEG string.
        is_base64 (bool): Whether image_data is base64 encoded.
    
    Returns:
        The API response content.
    """
    if is_base64:
        img_uri = f"data:image/jpeg;base64,{image_data}"
        message = [
            {"type": "text", "text": "What's in this image?"},
            {"type": "image_url", "image_url": img_uri}
        ]
    else:
        message = [
            {"type": "text", "text": "What's in this image?"},
            {"type": "image_url", "image_url": image_data}
        ]
    messages = [{"role": "user", "content": message}]
    response = client.chat.complete(model=MODEL, messages=messages)
    return response.choices[0].message.content

def process_video(video_source, is_url=False, max_retries=3):
    """
    Processes a video by extracting frames and sending each frame to the API
    with context from previous frames. If the context grows too long (over 10,000 tokens),
    it uses call_llm to summarize it.
    
    Args:
        video_source (str): Path or URL of the video.
        is_url (bool): Whether video_source is a URL.
        max_retries (int): Maximum retry attempts per frame.
    
    Returns:
        A list of responses (one per processed frame).
    """
    frame_outputs = []
    context_text = ""
    
    # If the video is provided as a URL, download it to a temporary file.
    if is_url:
        import requests
        resp = requests.get(video_source)
        if resp.status_code != 200:
            raise Exception("Failed to download video.")
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
            tmp.write(resp.content)
            video_file = tmp.name
    else:
        video_file = video_source

    # Open video file with OpenCV
    cap = cv2.VideoCapture(video_file)
    if not cap.isOpened():
        raise Exception("Could not open video.")
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_interval = int(fps) if fps > 0 else 1  # sample approx. one frame per second

    frame_index = 0
    extracted_frames = []
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if frame_index % frame_interval == 0:
            # Convert frame to JPEG and then to base64
            ret2, buffer = cv2.imencode('.jpg', frame)
            if ret2:
                base64_frame = base64.b64encode(buffer).decode('utf-8')
                extracted_frames.append(base64_frame)
        frame_index += 1
    cap.release()
    if is_url:
        os.remove(video_file)

    # Process each extracted frame sequentially (to preserve context)
    for i, frame_base64 in enumerate(extracted_frames):
        attempt = 0
        while attempt < max_retries:
            try:
                # Build the prompt with context from previous frames
                prompt_text = f"Frame {i+1} of the video. "
                if context_text:
                    prompt_text += f"Previous frames context: {context_text} "
                prompt_text += "What's in this frame?"
                message = [
                    {"type": "text", "text": prompt_text},
                    {"type": "image_url", "image_url": f"data:image/jpeg;base64,{frame_base64}"}
                ]
                messages = [{"role": "user", "content": message}]
                response = client.chat.complete(model=MODEL, messages=messages)
                frame_output = response.choices[0].message.content
                frame_outputs.append(frame_output)
                # Append current frame output to the running context
                context_text += " " + frame_output
                # If context is too long, summarize it.
                if count_tokens(context_text) > 10000:
                    context_text = call_llm(
                        developer_prompt="Summarize the following context from video frames:",
                        user_prompt=context_text,
                        reasoning_effort="high"
                    )
                break
            except Exception as e:
                attempt += 1
                print(f"Error processing frame {i+1}: {e}. Retrying in 60 seconds (Attempt {attempt}/{max_retries})...")
                time.sleep(60)
        else:
            frame_outputs.append(f"Error processing frame {i+1} after {max_retries} attempts.")
    return frame_outputs

def process_gif(gif_source, is_url=False, max_retries=3):
    """
    Processes a multi-frame GIF (animated) similarly to a video.
    
    Args:
        gif_source (str): Path or URL of the GIF.
        is_url (bool): Whether gif_source is a URL.
        max_retries (int): Maximum retry attempts per frame.
    
    Returns:
        A list of responses (one per processed frame).
    """
    # Load the GIF using PIL
    if is_url:
        import requests
        resp = requests.get(gif_source)
        if resp.status_code != 200:
            raise Exception("Failed to download GIF.")
        gif_bytes = resp.content
        gif_img = Image.open(io.BytesIO(gif_bytes))
    else:
        gif_img = Image.open(gif_source)
    
    # Check if GIF is animated (has multiple frames)
    try:
        gif_img.seek(1)
        is_animated = True
    except EOFError:
        is_animated = False
    
    if not is_animated:
        # Not animated: treat as a static image
        gif_img = gif_img.convert("RGB")
        buffered = io.BytesIO()
        gif_img.save(buffered, format="JPEG")
        base64_image = base64.b64encode(buffered.getvalue()).decode('utf-8')
        return process_image(base64_image, is_base64=True)
    
    # Process each frame for an animated GIF
    frames = []
    gif_img.seek(0)
    for frame in ImageSequence.Iterator(gif_img):
        frame = frame.convert("RGB")
        buffered = io.BytesIO()
        frame.save(buffered, format="JPEG")
        frame_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
        frames.append(frame_base64)
    
    frame_outputs = []
    context_text = ""
    for i, frame_base64 in enumerate(frames):
        attempt = 0
        while attempt < max_retries:
            try:
                prompt_text = f"Frame {i+1} of the GIF. "
                if context_text:
                    prompt_text += f"Previous frames context: {context_text} "
                prompt_text += "What's in this frame?"
                message = [
                    {"type": "text", "text": prompt_text},
                    {"type": "image_url", "image_url": f"data:image/jpeg;base64,{frame_base64}"}
                ]
                messages = [{"role": "user", "content": message}]
                response = client.chat.complete(model=MODEL, messages=messages)
                frame_output = response.choices[0].message.content
                frame_outputs.append(frame_output)
                context_text += " " + frame_output
                if count_tokens(context_text) > 10000:
                    context_text = call_llm(
                        developer_prompt="Summarize the following context from GIF frames:",
                        user_prompt=context_text,
                        reasoning_effort="high"
                    )
                break
            except Exception as e:
                attempt += 1
                print(f"Error processing GIF frame {i+1}: {e}. Retrying in 60 seconds (Attempt {attempt}/{max_retries})...")
                time.sleep(60)
        else:
            frame_outputs.append(f"Error processing GIF frame {i+1} after {max_retries} attempts.")
    return frame_outputs

def process_media(source, max_retries=3):
    """
    Processes a single media source that may be an image, video, or animated GIF.
    It will handle local files or URLs and perform conversion if necessary.
    
    Args:
        source (str): The URL or local file path.
        max_retries (int): Maximum retry attempts for each call.
    
    Returns:
        The processed output (a string for images or a list of frame outputs for videos/GIFs).
    """
    is_url = source.lower().startswith("http")
    ext = os.path.splitext(source)[-1].lower()
    
    video_extensions = [".mp4", ".mov", ".avi", ".mkv"]
    gif_extension = ".gif"
    
    # For GIF files, check if animated and process accordingly.
    if ext == gif_extension:
        return process_gif(source, is_url=is_url, max_retries=max_retries)
    elif ext in video_extensions:
        return process_video(source, is_url=is_url, max_retries=max_retries)
    else:
        # Process as a static image.
        if is_url:
            return process_image(source, is_base64=False)
        else:
            # For local image files, if not in an allowed format, convert to JPEG.
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                img = Image.open(source).convert("RGB")
                buffered = io.BytesIO()
                img.save(buffered, format="JPEG")
                base64_image = base64.b64encode(buffered.getvalue()).decode('utf-8')
                return process_image(base64_image, is_base64=True)
            else:
                with open(source, "rb") as f:
                    image_bytes = f.read()
                base64_image = base64.b64encode(image_bytes).decode('utf-8')
                return process_image(base64_image, is_base64=True)

def process_media_concurrently(sources, max_retries=3):
    """
    Processes one or more media sources concurrently and returns the outputs
    in the same order as the input list.
    
    Args:
        sources (str or list): A single source or a list of media sources.
        max_retries (int): Maximum retry attempts for each media item.
    
    Returns:
        A list of results corresponding to each media source.
    """
    if not isinstance(sources, list):
        sources = [sources]
    results = [None] * len(sources)
    with ThreadPoolExecutor(max_workers=len(sources)) as executor:
        future_to_index = {}
        for idx, source in enumerate(sources):
            future = executor.submit(process_media, source, max_retries)
            future_to_index[future] = idx
        for future in as_completed(future_to_index):
            idx = future_to_index[future]
            try:
                results[idx] = future.result()
            except Exception as e:
                results[idx] = {"error": str(e)}
    return results

# ----------------------------------------------------------------------------
# Additional helper functions for handling the OCR response markdown and images
# ----------------------------------------------------------------------------

def replace_images_in_markdown(markdown_str: str, images_dict: dict) -> str:
    """
    Replaces image references (e.g., ![img-0.jpeg](img-0.jpeg))
    with inline data URI (base64) strings from images_dict.
    """
    for img_name, base64_str in images_dict.items():
        # In the OCR markdown, an image might be referenced as ![img-0.jpeg](img-0.jpeg).
        # We replace that markdown link with the data URI string.
        markdown_str = markdown_str.replace(
            f"![{img_name}]({img_name})",
            f"![{img_name}]({base64_str})"
        )
    return markdown_str

def get_combined_markdown(ocr_response: OCRResponse) -> str:
    """
    Combines all page markdowns into one string, replacing the image references
    with their base64 versions (assuming they come in the format "data:image/jpeg;base64,...").
    """
    markdowns = []
    for page in ocr_response.pages:
        image_data = {}
        for img in page.images:
            image_data[img.id] = img.image_base64
        page_markdown = replace_images_in_markdown(page.markdown, image_data)
        markdowns.append(page_markdown)

    return "\n\n".join(markdowns)