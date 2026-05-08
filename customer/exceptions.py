from rest_framework.views import exception_handler
from rest_framework import status
from rest_framework.response import Response
from rest_framework.exceptions import Throttled


def custom_exception_handler(exc, context):
    """
    Custom exception handler for DRF that formats responses to match
    the project's standard response format.
    
    Standard format:
    {
        "status": "failed",
        "response_code": <status_code>,
        "message": <error_message>,
        "error": <additional_error_details>  # optional
    }
    """
    # Call REST framework's default exception handler first
    response = exception_handler(exc, context)
    
    if response is not None:
        # Check if the error is already in the standard format
        # (e.g., from custom authentication)
        if isinstance(response.data, dict):
            has_status = 'status' in response.data
            has_response_code = 'response_code' in response.data
            has_message = 'message' in response.data
            
            # If already in standard format, return as-is
            if has_status and has_response_code and has_message:
                # Extract the actual values (they might be ErrorDetail objects)
                clean_data = {}
                for key, value in response.data.items():
                    # Convert ErrorDetail to string
                    if hasattr(value, 'code'):  # It's an ErrorDetail object
                        clean_data[key] = str(value)
                    else:
                        clean_data[key] = value
                
                response.data = clean_data
                return response
        
        # Handle throttle exceptions specifically
        if isinstance(exc, Throttled):
            custom_response_data = {
                'status': 'failed',
                'response_code': status.HTTP_429_TOO_MANY_REQUESTS,
                'message': f"Request was throttled. Expected available in {exc.wait} seconds." if exc.wait else "Request was throttled.",
            }
            
            # Add wait time as a separate field for easier parsing
            if exc.wait:
                custom_response_data['wait_time'] = exc.wait
            
            response.data = custom_response_data
            
        # Handle other DRF exceptions
        else:
            # Get the error message
            if isinstance(response.data, dict):
                # Extract the first error message
                if 'detail' in response.data:
                    error_message = response.data['detail']
                else:
                    # Handle field-specific errors
                    error_message = response.data
            elif isinstance(response.data, list):
                error_message = response.data[0] if response.data else "An error occurred"
            else:
                error_message = str(response.data)
            
            # Format response to match project standard
            custom_response_data = {
                'status': 'failed',
                'response_code': response.status_code,
                'message': error_message if isinstance(error_message, str) else str(error_message),
            }
            
            # Add original error data if it's not just a simple detail message
            if isinstance(response.data, dict) and 'detail' not in response.data:
                custom_response_data['error'] = response.data
            
            response.data = custom_response_data
    
    return response

