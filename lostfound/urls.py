
from django.urls import path
from . import views

urlpatterns = [

    path('report/', views.create_item, name='create_item'),

    # Separate item lists
    path('items/', views.item_list, name='item_list'),
    path('lost-items/', views.lost_item_list, name='lost_item_list'),
    path('found-items/', views.found_item_list, name='found_item_list'),

    # Separate claims list
    path('claims/', views.claims_list, name='claims_list'),

    # Item details and claims
    path('item/<int:id>/', views.item_detail, name='item_detail'),
    path('item/<int:id>/claim/', views.submit_claim, name='submit_claim'),
    path('item/<int:id>/claims/', views.claim_requests, name='claim_requests'),

    path('claim/<int:id>/update/', views.update_claim_status, name='update_claim_status'),
    path('claim/<int:id>/confirm/', views.confirm_return, name='confirm_return'),

    # Edit and delete
    path('item/<int:id>/edit/', views.edit_item, name='edit_item'),
    path('item/<int:id>/delete/', views.delete_item, name='delete_item'),

    # Feedback
    path('feedback/', views.submit_feedback, name='submit_feedback'),
]
