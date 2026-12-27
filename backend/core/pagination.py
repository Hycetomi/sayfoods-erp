from rest_framework.pagination import PageNumberPagination


class ERPPageNumberPagination(PageNumberPagination):
    """Default 25 rows per page; clients may ask for up to 500 with ?page_size= (e.g. for dropdowns)."""

    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 500
