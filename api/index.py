import os
import sys

# add project root to path so Django can find the modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'routing_api.settings')

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()

# vercel expects a handler named 'handler' or the wsgi app
app = application
