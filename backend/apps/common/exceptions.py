from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        if isinstance(response.data, dict) and "detail" in response.data:
            message = response.data["detail"]
            errors = None
        else:
            message = "Request validation failed."
            errors = response.data
        response.data = {
            "status_code": response.status_code,
            "message": str(message) if not isinstance(message, (list, dict)) else "Request failed.",
            "errors": errors if errors is not None else response.data,
        }
    return response
