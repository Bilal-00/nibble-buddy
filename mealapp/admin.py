# from django.contrib import admin
# from .models import Product, Plan, Subscription

# @admin.register(Product)
# class ProductAdmin(admin.ModelAdmin):
#     list_display = ('name', 'price', 'stock')
#     search_fields = ('name',)
#     ordering = ('name',)
#     list_editable = ('price', 'stock')

# @admin.register(Plan)
# class PlanAdmin(admin.ModelAdmin):
#     list_display = ('product_name', 'interval', 'interval_count', 'trial_period_days', 'active')
#     list_filter = ('active', 'interval')
#     search_fields = ('product__name', 'stripe_price_id')
#     ordering = ('product__name', 'interval')

#     def product_name(self, obj):
#         return obj.product.name
#     product_name.short_description = "Product"

# @admin.register(Subscription)
# class SubscriptionAdmin(admin.ModelAdmin):
#     list_display = (
#         'user_email', 'plan', 'status',
#         'current_period_start', 'current_period_end', 'cancel_at_period_end'
#     )
#     list_filter = ('status', 'cancel_at_period_end')
#     search_fields = ('user__email', 'stripe_subscription_id')
#     readonly_fields = ('created_at',)
#     date_hierarchy = 'current_period_start'
#     ordering = ('-current_period_start',)

#     def user_email(self, obj):
#         return obj.user.email_address
#     user_email.short_description = "User Email"


