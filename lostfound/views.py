
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.core.paginator import Paginator

from .models import Item, Claim, Feedback
from .forms import ItemForm, ClaimForm


# Automatically maintain item status according to its claims
def sync_item_status(item):

    # Do not change completed or manually closed items
    if item.status in ['RETURNED', 'RECEIVED', 'CLOSED']:
        return

    active_claims = Claim.objects.filter(
        item=item,
        status__in=['PENDING', 'APPROVED']
    ).exists()

    if active_claims:
        new_status = 'CLAIM_PENDING'
    else:
        new_status = 'ACTIVE'

    if item.status != new_status:
        item.status = new_status
        item.save(update_fields=['status', 'updated_at'])


# Create Lost or Found Item
@login_required
def create_item(request):

    if request.method == 'POST':
        form = ItemForm(request.POST, request.FILES)

        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.status = 'ACTIVE'
            item.save()

            messages.success(
                request,
                'Item reported successfully!'
            )

            return redirect('item_list')

    else:
        form = ItemForm()

    return render(
        request,
        'item_pages/create_item.html',
        {'form': form}
    )


# Display Lost or Found Items with Search, Filters and Pagination
@login_required
def item_list(request):

    items = Item.objects.all().order_by('-created_at')

    # Search by item name, description and location
    search_query = request.GET.get('search', '').strip()

    if search_query:
        items = items.filter(
            Q(item_name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(location__icontains=search_query)
        )

    # Filter by Lost or Found
    selected_type = request.GET.get('item_type', '')

    if selected_type in ['LOST', 'FOUND']:
        items = items.filter(item_type=selected_type)
    else:
        selected_type = ''

    # Filter by category
    selected_category = request.GET.get('category', '')

    valid_categories = [
        value for value, label in Item.CATEGORIES
    ]

    if selected_category in valid_categories:
        items = items.filter(category=selected_category)
    else:
        selected_category = ''

    # Pagination: 6 items per page
    paginator = Paginator(items, 6)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Preserve search and filters when changing pages
    query_params = request.GET.copy()
    query_params.pop('page', None)
    query_string = query_params.urlencode()

    context = {
        'items': page_obj.object_list,
        'page_obj': page_obj,
        'search_query': search_query,
        'selected_type': selected_type,
        'selected_category': selected_category,
        'categories': Item.CATEGORIES,
        'query_string': query_string,
        'total_items': paginator.count,
    }

    return render(
        request,
        'item_pages/item_list.html',
        context
    )


# Display Single Item Details
@login_required
def item_detail(request, id):

    item = get_object_or_404(Item, id=id)

    approved_claim = Claim.objects.filter(
        item=item,
        status='APPROVED'
    ).first()

    return render(
        request,
        'item_pages/item_detail.html',
        {
            'item': item,
            'approved_claim': approved_claim
        }
    )


# Submit Claim Request
@login_required
def submit_claim(request, id):

    item = get_object_or_404(Item, id=id)

    if item.item_type != 'FOUND':
        return redirect('item_detail', id=item.id)

    if item.user == request.user:
        return redirect('item_detail', id=item.id)

    if item.status != 'ACTIVE':
        return redirect('item_detail', id=item.id)

    existing_claim = Claim.objects.filter(
        item=item,
        claimant=request.user
    ).exists()

    if existing_claim:
        return redirect('item_detail', id=item.id)

    if request.method == 'POST':

        form = ClaimForm(request.POST)

        if form.is_valid():

            claim = form.save(commit=False)
            claim.item = item
            claim.claimant = request.user
            claim.lost_item = None
            claim.status = 'PENDING'
            claim.save()

            sync_item_status(item)

            messages.success(
                request,
                'Your claim has been submitted successfully!'
            )

            return redirect('item_detail', id=item.id)

    else:
        form = ClaimForm()

    return render(
        request,
        'item_pages/submit_claim.html',
        {
            'form': form,
            'item': item
        }
    )


# View Claim Requests
@login_required
def claim_requests(request, id):

    item = get_object_or_404(Item, id=id)

    if item.user != request.user:
        messages.error(
            request,
            'You are not allowed to view these claim requests.'
        )
        return redirect('item_detail', id=item.id)

    claims = Claim.objects.filter(
        item=item
    ).order_by('-created_at')

    return render(
        request,
        'item_pages/claim_requests.html',
        {
            'item': item,
            'claims': claims
        }
    )


# Approve or Reject Claim Request
@login_required
def update_claim_status(request, id):

    if request.method != 'POST':
        return redirect('item_list')

    with transaction.atomic():

        claim = get_object_or_404(
            Claim.objects.select_for_update(),
            id=id
        )

        item = get_object_or_404(
            Item.objects.select_for_update(),
            id=claim.item_id
        )

        # Only item owner can approve or reject
        if item.user != request.user:
            messages.error(
                request,
                'You are not allowed to update this claim.'
            )
            return redirect('item_detail', id=item.id)

        # Only pending claims can be updated
        if claim.status != 'PENDING':
            messages.error(
                request,
                'This claim has already been processed.'
            )
            return redirect('claim_requests', id=item.id)

        # Do not process claims for completed or closed items
        if item.status in ['RETURNED', 'RECEIVED', 'CLOSED']:
            messages.error(
                request,
                'Claims cannot be updated because this item is already completed or closed.'
            )
            return redirect('claim_requests', id=item.id)

        action = request.POST.get('action')

        if action == 'approve':

            # Check whether another claim is already approved
            already_approved = Claim.objects.filter(
                item=item,
                status='APPROVED'
            ).exclude(id=claim.id).exists()

            if already_approved:
                messages.error(
                    request,
                    'Another claim for this item is already approved.'
                )

            else:
                claim.status = 'APPROVED'
                claim.save(update_fields=['status'])

                sync_item_status(item)

                messages.success(
                    request,
                    'Claim approved successfully!'
                )

        elif action == 'reject':

            claim.status = 'REJECTED'
            claim.save(update_fields=['status'])

            sync_item_status(item)

            messages.success(
                request,
                'Claim rejected successfully!'
            )

        else:
            messages.error(
                request,
                'Invalid claim action.'
            )

    return redirect('claim_requests', id=item.id)


# Confirm Item Return
@login_required
def confirm_return(request, id):

    if request.method != 'POST':
        return redirect('item_list')

    with transaction.atomic():

        claim = get_object_or_404(
            Claim.objects.select_for_update(),
            id=id,
            status='APPROVED'
        )

        item = get_object_or_404(
            Item.objects.select_for_update(),
            id=claim.item_id
        )

        # Do not allow confirmation for completed or closed items
        if item.status in ['RETURNED', 'RECEIVED', 'CLOSED']:
            messages.info(
                request,
                'This item return has already been completed or closed.'
            )
            return redirect('item_detail', id=item.id)

        # Only claimant or finder can confirm the return
        if request.user == claim.claimant:

            if claim.claimant_confirmed:
                messages.info(
                    request,
                    'You have already confirmed the return.'
                )
                return redirect('item_detail', id=item.id)

            claim.claimant_confirmed = True

        elif request.user == item.user:

            if claim.finder_confirmed:
                messages.info(
                    request,
                    'You have already confirmed the return.'
                )
                return redirect('item_detail', id=item.id)

            claim.finder_confirmed = True

        else:
            messages.error(
                request,
                'You are not authorized to confirm this return.'
            )
            return redirect('item_detail', id=item.id)

        claim.save(
            update_fields=[
                'claimant_confirmed',
                'finder_confirmed'
            ]
        )

        # Complete return only after both confirmations
        if claim.claimant_confirmed and claim.finder_confirmed:

            item.status = 'RETURNED'
            item.save(
                update_fields=['status', 'updated_at']
            )

            # Update related lost item as received
            lost_item = claim.lost_item

            if (
                lost_item
                and lost_item.user == claim.claimant
                and lost_item.item_type == 'LOST'
            ):
                lost_item.status = 'RECEIVED'
                lost_item.save(
                    update_fields=['status', 'updated_at']
                )

            messages.success(
                request,
                'Item return has been successfully confirmed by both users!'
            )

        else:
            messages.success(
                request,
                'Your return confirmation has been recorded.'
            )

    return redirect('item_detail', id=item.id)


# Edit Lost or Found Item
@login_required
def edit_item(request, id):

    item = get_object_or_404(Item, id=id)

    # Only item owner can edit
    if item.user != request.user:
        messages.error(
            request,
            'You are not allowed to edit this item.'
        )
        return redirect('item_list')

    # Do not allow editing completed items
    if item.status in ['RETURNED', 'RECEIVED', 'CLOSED']:
        messages.error(
            request,
            'This item cannot be edited because its return process is completed or it is closed.'
        )
        return redirect('item_detail', id=item.id)

    # Check pending or approved claims
    active_claim = Claim.objects.filter(
        item=item,
        status__in=['PENDING', 'APPROVED']
    ).exists()

    if active_claim:
        messages.error(
            request,
            'This item cannot be edited while a claim is pending or approved.'
        )
        return redirect('item_detail', id=item.id)

    if request.method == 'POST':

        form = ItemForm(
            request.POST,
            request.FILES,
            instance=item
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Item updated successfully!'
            )

            return redirect('item_detail', id=item.id)

    else:
        form = ItemForm(instance=item)

    return render(
        request,
        'item_pages/edit_item.html',
        {
            'form': form,
            'item': item
        }
    )


# Delete Lost or Found Item
@login_required
def delete_item(request, id):

    item = get_object_or_404(Item, id=id)

    # Only item owner can delete the item
    if item.user != request.user:
        messages.error(
            request,
            'You are not allowed to delete this item.'
        )
        return redirect('item_list')

    # Delete only through POST request
    if request.method == 'POST':

        # Protect items with pending or approved claims
        active_claim = Claim.objects.filter(
            item=item,
            status__in=['PENDING', 'APPROVED']
        ).exists()

        if active_claim:
            messages.error(
                request,
                'This item cannot be deleted because it has a pending or approved claim.'
            )

            return redirect('item_detail', id=item.id)

        item.delete()

        messages.success(
            request,
            'Item has been deleted successfully.'
        )

        return redirect('item_list')

    return render(
        request,
        'item_pages/delete_item.html',
        {'item': item}
    )


# Student Feedback Submission
@login_required
def submit_feedback(request):

    if request.method == 'POST':

        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()
        rating = request.POST.get('rating', '5')

        if not subject or not message:
            return render(
                request,
                'item_pages/submit_feedback.html',
                {'error': 'Please fill in all fields.'}
            )

        if rating not in ['1', '2', '3', '4', '5']:
            rating = '5'

        Feedback.objects.create(
            user=request.user,
            subject=subject,
            message=message,
            rating=int(rating)
        )

        return render(
            request,
            'item_pages/submit_feedback.html',
            {
                'success': 'Your feedback has been submitted successfully!'
            }
        )

    return render(
        request,
        'item_pages/submit_feedback.html'
    )
