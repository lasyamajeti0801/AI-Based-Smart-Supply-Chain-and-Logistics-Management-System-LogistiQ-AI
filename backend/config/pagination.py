"""Custom pagination classes for LogistiQ AI APIs."""

from rest_framework.pagination import PageNumberPagination


class StandardResultsSetPagination(PageNumberPagination):
    """Standard paginated response supporting client-requested page sizes."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
