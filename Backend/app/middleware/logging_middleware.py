import time
import uuid
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
from ..utils.logger import log_request, log_response, log_error

class LoggingMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp):
        super().__init__(app)

    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        # Log request
        path = request.url.path
        method = request.method
        
        # Only log request body for specific endpoints
        request_body = None
        if path == "/api/ticket" and method == "POST":
            try:
                request_body = await request.json()
            except Exception:
                request_body = "Could not parse JSON body"
        
        log_request(request_id, method, path, request_body)
        
        # Process request and measure time
        start_time = time.time()
        try:
            response = await call_next(request)
            process_time = round((time.time() - start_time) * 1000)
            
            # Log response
            log_response(request_id, response.status_code, None, process_time)
            
            # Add request ID to response headers
            response.headers["X-Request-ID"] = request_id
            
            return response
        except Exception as e:
            process_time = round((time.time() - start_time) * 1000)
            log_error(request_id, e, {"path": path, "method": method})
            raise e