from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from django.contrib.auth.models import User, Group
from django.shortcuts import get_object_or_404
from datetime import date
from .models import Category, MenuItem, Cart, Order, OrderItem
from .serializers import (
    CategorySerializer,
    MenuItemSerializer,
    UserSerializer,
    CartSerializer,
    OrderSerializer,
    OrderCreateSerializer,
    OrderUpdateSerializer,
)
from rest_framework import serializers
from .permissions import IsManager, IsDeliveryCrew, IsCustomer


class MenuItemsView(generics.ListCreateAPIView):
    queryset = MenuItem.objects.select_related("category").all()
    serializer_class = MenuItemSerializer
    ordering_fields = ["price", "title"]
    filterset_fields = ["category", "featured"]
    search_fields = ["title", "category__title"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsManager()]
        return [IsAuthenticated()]


class SingleMenuItemView(generics.RetrieveUpdateDestroyAPIView):
    queryset = MenuItem.objects.all()
    serializer_class = MenuItemSerializer

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsManager()]


class CategoryView(generics.ListCreateAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsManager()]
        return [IsAuthenticated()]


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, IsManager])
def manager_users_view(request):
    if request.method == "GET":
        managers = User.objects.filter(groups__name="Manager")
        serializer = UserSerializer(managers, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    if request.method == "POST":
        username = request.data.get("username")
        if not username:
            return Response(
                {"message": "Username is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        user = get_object_or_404(User, username=username)
        manager_group = Group.objects.get(name="Manager")
        manager_group.user_set.add(user)

        return Response(
            {"message": "User added to Manager group"}, status=status.HTTP_201_CREATED
        )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, IsManager])
def manager_user_delete_view(request, userId):
    user = get_object_or_404(User, pk=userId)
    manager_group = Group.objects.get(name="Manager")
    manager_group.user_set.remove(user)

    return Response(
        {"message": "User removed from Manager group"}, status=status.HTTP_200_OK
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, IsManager])
def delivery_crew_users_view(request):
    if request.method == "GET":
        delivery_crew = User.objects.filter(groups__name="Delivery crew")
        serializer = UserSerializer(delivery_crew, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    if request.method == "POST":
        username = request.data.get("username")
        if not username:
            return Response(
                {"message": "Username is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        user = get_object_or_404(User, username=username)
        delivery_crew_group = Group.objects.get(name="Delivery crew")
        delivery_crew_group.user_set.add(user)

        return Response(
            {"message": "User added to Delivery crew group"},
            status=status.HTTP_201_CREATED,
        )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, IsManager])
def delivery_crew_user_delete_view(request, userId):
    user = get_object_or_404(User, pk=userId)
    delivery_crew_group = Group.objects.get(name="Delivery crew")
    delivery_crew_group.user_set.remove(user)

    return Response(
        {"message": "User removed from Delivery crew group"}, status=status.HTTP_200_OK
    )


class CartView(generics.ListCreateAPIView, generics.DestroyAPIView):
    serializer_class = CartSerializer
    permission_classes = [IsAuthenticated, IsCustomer]

    def get_queryset(self):
        return Cart.objects.filter(user=self.request.user).select_related("menuitem")

    def perform_create(self, serializer):
        menuitem_id = self.request.data.get("menuitem_id")
        quantity = int(self.request.data.get("quantity", 1))

        menuitem = get_object_or_404(MenuItem, pk=menuitem_id)

        serializer.save(
            user=self.request.user, menuitem_id=menuitem_id, quantity=quantity
        )

    def delete(self, request, *args, **kwargs):
        Cart.objects.filter(user=request.user).delete()
        return Response(
            {"message": "All cart items deleted"}, status=status.HTTP_200_OK
        )


class OrderView(generics.ListCreateAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "delivery_crew"]
    ordering_fields = ["date", "total"]

    def get_queryset(self):
        user = self.request.user

        if user.groups.filter(name="Manager").exists():
            return Order.objects.all().prefetch_related("orderitem_set__menuitem")

        if user.groups.filter(name="Delivery crew").exists():
            return Order.objects.filter(delivery_crew=user).prefetch_related(
                "orderitem_set__menuitem"
            )

        return Order.objects.filter(user=user).prefetch_related(
            "orderitem_set__menuitem"
        )

    def get_serializer_class(self):
        if self.request.method == "POST":
            return OrderCreateSerializer
        return OrderSerializer

    def perform_create(self, serializer):
        cart_items = Cart.objects.filter(user=self.request.user)

        if not cart_items.exists():
            raise serializers.ValidationError("Cart is empty")

        total = sum(item.price for item in cart_items)

        order = serializer.save(user=self.request.user, total=total, date=date.today())

        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                menuitem=cart_item.menuitem,
                quantity=cart_item.quantity,
                unit_price=cart_item.unit_price,
                price=cart_item.price,
            )

        cart_items.delete()

        return order


class SingleOrderView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        if user.groups.filter(name="Manager").exists():
            return Order.objects.all()

        if user.groups.filter(name="Delivery crew").exists():
            return Order.objects.filter(delivery_crew=user)

        return Order.objects.filter(user=user)

    def get_serializer_class(self):
        if self.request.method in ["PUT", "PATCH"]:
            return OrderUpdateSerializer
        return OrderSerializer

    def update(self, request, *args, **kwargs):
        order = self.get_object()
        user = request.user

        if user.groups.filter(name="Delivery crew").exists():
            if "status" in request.data:
                order.status = request.data["status"]
                order.save()
                return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)
            return Response(
                {"message": "Delivery crew can only update status"},
                status=status.HTTP_403_FORBIDDEN,
            )

        if user.groups.filter(name="Manager").exists():
            return super().update(request, *args, **kwargs)

        return Response(
            {"message": "You do not have permission to update this order"},
            status=status.HTTP_403_FORBIDDEN,
        )

    def destroy(self, request, *args, **kwargs):
        if not request.user.groups.filter(name="Manager").exists():
            return Response(
                {"message": "Only managers can delete orders"},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)
