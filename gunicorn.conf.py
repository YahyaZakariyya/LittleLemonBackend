# Gunicorn configuration file
import multiprocessing

# Bind to localhost (Nginx will proxy to this)
bind = "127.0.0.1:8000"

# Number of worker processes
workers = multiprocessing.cpu_count() * 2 + 1

# Worker class
worker_class = "sync"

# Timeout
timeout = 30

# Logging
accesslog = "-"
errorlog = "-"
loglevel = "info"

# Process naming
proc_name = "littlelemon"

# Reload on code changes (disable in production)
reload = False
