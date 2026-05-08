from rest_framework.pagination import PageNumberPagination
from urllib.parse import urlencode
from rest_framework.response import Response

class ApplicantPagination(PageNumberPagination):
    page_size = 6
    page_size_query_param = "page_size"
    max_page_size = 100

