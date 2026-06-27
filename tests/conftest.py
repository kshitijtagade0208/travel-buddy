import os
import unittest.mock
from google.auth.credentials import Credentials

# Set dummy environment variables to satisfy cloud initializers
os.environ["GOOGLE_CLOUD_PROJECT"] = "dummy-project"
os.environ["GOOGLE_CLOUD_LOCATION"] = "us-central1"

class DummyCredentials(Credentials):
    def __init__(self):
        super().__init__()
        self.token = None

    @property
    def quota_project_id(self):
        return "dummy-project"

    @property
    def valid(self):
        return True

    def refresh(self, request):
        pass

    def apply(self, headers, token=None):
        pass

    def before_request(self, request, method, url, headers):
        pass

# Save original default function
import google.auth
original_default = google.auth.default

# Wrap AdkApp.set_up to mock google auth default only during setup
from vertexai.agent_engines.templates.adk import AdkApp
original_set_up = AdkApp.set_up

def wrapped_set_up(self, *args, **kwargs):
    google.auth.default = lambda *args, **kwargs: (DummyCredentials(), "dummy-project")
    try:
        return original_set_up(self, *args, **kwargs)
    finally:
        google.auth.default = original_default

AdkApp.set_up = wrapped_set_up

# Mock vertexai.init
import vertexai
original_vertexai_init = vertexai.init
def wrapped_vertexai_init(*args, **kwargs):
    google.auth.default = lambda *args, **kwargs: (DummyCredentials(), "dummy-project")
    try:
        return original_vertexai_init(*args, **kwargs)
    finally:
        google.auth.default = original_default

vertexai.init = wrapped_vertexai_init

# Mock google cloud logging
import google.cloud.logging
mock_logger = unittest.mock.Mock()
mock_client = unittest.mock.Mock()
mock_client.logger.return_value = mock_logger
google.cloud.logging.Client = unittest.mock.Mock(return_value=mock_client)

# Import the runtime app to trigger the module-level instantiation using mock auth
google.auth.default = lambda *args, **kwargs: (DummyCredentials(), "dummy-project")
try:
    from app.agent_runtime_app import agent_runtime
except Exception as e:
    pass
finally:
    google.auth.default = original_default
