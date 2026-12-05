from django.conf import settings


class CorsMiddleware:
    """
    Simple CORS middleware.
    In production (Vercel): same-origin only (no CORS headers needed).
    In dev (DEBUG=true): allow localhost origins for local frontend.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        response = self.get_response(request)
        
        origin = request.headers.get('Origin', '')
        
        if settings.CORS_ALLOW_LOCALHOST and self._is_localhost(origin):
            response['Access-Control-Allow-Origin'] = origin
            response['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
            response['Access-Control-Allow-Headers'] = 'Content-Type'
        
        return response
    
    def _is_localhost(self, origin: str) -> bool:
        return origin.startswith('http://localhost') or origin.startswith('http://127.0.0.1')
