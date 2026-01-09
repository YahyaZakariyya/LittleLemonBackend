from django.urls import path
from . import views

urlpatterns = [
    # Menu items endpoints
    path("menu-items", views.MenuItemsView.as_view(), name="menu-items"),
    path(
        "menu-items/<int:pk>",
        views.SingleMenuItemView.as_view(),
        name="single-menu-item",
    ),
    # Category endpoints
    path("categories", views.CategoryView.as_view(), name="categories"),
    # User group management endpoints
    path("groups/manager/users", views.manager_users_view, name="manager-users"),
    path(
        "groups/manager/users/<int:userId>",
        views.manager_user_delete_view,
        name="manager-user-delete",
    ),
    path(
        "groups/delivery-crew/users",
        views.delivery_crew_users_view,
        name="delivery-crew-users",
    ),
    path(
        "groups/delivery-crew/users/<int:userId>",
        views.delivery_crew_user_delete_view,
        name="delivery-crew-user-delete",
    ),
    # Cart endpoints
    path("cart/menu-items", views.CartView.as_view(), name="cart"),
    # Order endpoints
    path("orders", views.OrderView.as_view(), name="orders"),
    path("orders/<int:pk>", views.SingleOrderView.as_view(), name="single-order"),
]
