
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.core.paginator import Paginator

from .models import Item, Claim, Feedback
from .forms import ItemForm, ClaimForm


# Automatically maintain item status
def sync_item_status(item):

    if item.status in ['RETURNED', 'RECEIVED', 'CLOSED']:
        return

    active_claims = Claim.objects.filter(
        item=item,
        status__in=['PENDING', 'APPROVED']
    ).exists()

    new_status = 'CLAIM_PENDING' if active_claims else 'ACTIVE'

    if item.status != new_status:
        item.status = new_status
        item.save(update_fields=['status', 'updated_at'])


# Common function for item listings
def display_items(request, item_type=None):

    items = Item.objects.all().order_by('-created_at')

    if item_type:
        items = items.filter(item_type=item_type)

    search_query = request.GET.get('search', '').strip()

    if search_query:
        items = items.filter(
            Q(item_name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(location__icontains=search_query)
        )

    selected_category = request.GET.get('category', '')

    valid_categories = [
        value for value, label in Item.CATEGORIES
    ]

    if selected_category in valid_categories:
        items = items.filter(category=selected_category)
    else:
        selected_category = ''

    paginator = Paginator(items, 6)
    page_obj = paginator.get_page(request.GET.get('page'))

    query_params = request.GET.copy()
    query_params.pop('page', None)

    context = {
        'items': page_obj.object_list,
        'page_obj': page_obj,
        'search_query': search_query,
        'selected_category': selected_category,
        'categories': Item.CATEGORIES,
        'query_string': query_params.urlencode(),
        'total_items': paginator.count,
        'item_type': item_type,
    }

    if item_type == 'LOST':
        context['page_title'] = 'Lost Items'
        template = 'item_pages/lost_items.html'

    elif item_type == 'FOUND':
        context['page_title'] = 'Found Items'
        template = 'item_pages/found_items.html'

    else:
        context['page_title'] = 'All Items'
        template = 'item_pages/item_list.html'

    return render(request, template, context)


# All items - old route preserved
@login_required
def item_list(request):
    return display_items(request)


# Lost Items
@login_required
def lost_item_list(request):
    return display_items(request, 'LOST')


# Found Items
@login_required
def found_item_list(request):
    return display_items(request, 'FOUND')


# Separate Claims List
@login_required
def claims_list(request):

    claims = Claim.objects.filter(
        Q(claimant=request.user) |
        Q(item__user=request.user)
    ).select_related(
        'item',
        'claimant',
        'item__user'
    ).order_by('-created_at')

    status_filter = request.GET.get('status', '')

    if status_filter in ['PENDING', 'APPROVED', 'REJECTED']:
        claims = claims.filter(status=status_filter)

    context = {
        'claims': claims,
        'total_claims': claims.count(),
        'status_filter': status_filter,
    }

    return render(
        request,
        'item_pages/claims_list.html',
        context
    )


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

            if item.item_type == 'LOST':
                return redirect('lost_item_list')

            return redirect('found_item_list')

    else:
        form = ItemForm()

    return render(
        request,
        'item_pages/create_item.html',
        {'form': form}
    )


# Item Details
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


# Submit Claim
@login_required
def submit_claim(request, id):

    item = get_object_or_404(Item, id=id)

    if item.item_type != 'FOUND':
        messages.error(request, 'You can only claim found items.')
        return redirect('item_detail', id=item.id)

    if item.user == request.user:
        messages.error(request, 'You cannot claim your own item.')
        return redirect('item_detail', id=item.id)

    if item.status != 'ACTIVE':
        messages.error(request, 'This item is not available for claiming.')
        return redirect('item_detail', id=item.id)

    existing_claim = Claim.objects.filter(
        item=item,
        claimant=request.user
    ).exists()

    if existing_claim:
        messages.warning(request, 'You have already submitted a claim.')
        return redirect('claims_list')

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

            return redirect('claims_list')

    else:
        form = ClaimForm()

    return render(
        request,
        'item_pages/submit_claim.html',
        {'form': form, 'item': item}
    )


# View Claim Requests for a particular item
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
    ).select_related('claimant').order_by('-created_at')

    return render(
        request,
        'item_pages/claim_requests.html',
        {
            'item': item,
            'claims': claims
        }
    )


# Approve or Reject Claim
@login_required
def update_claim_status(request, id):

    if request.method != 'POST':
        return redirect('claims_list')

    with transaction.atomic():

        claim = get_object_or_404(
            Claim.objects.select_for_update(),
            id=id
        )

        item = get_object_or_404(
            Item.objects.select_for_update(),
            id=claim.item_id
        )

        if item.user != request.user:
            messages.error(request, 'You are not allowed to update this claim.')
            return redirect('claims_list')

        if claim.status != 'PENDING':
            messages.error(request, 'This claim has already been processed.')
            return redirect('claims_list')

        if item.status in ['RETURNED', 'RECEIVED', 'CLOSED']:
            messages.error(request, 'This item is already completed or closed.')
            return redirect('claims_list')

        action = request.POST.get('action')

        if action == 'approve':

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

                # Reject other pending claims for this item
                Claim.objects.filter(
                    item=item,
                    status='PENDING'
                ).exclude(id=claim.id).update(
                    status='REJECTED'
                )

                sync_item_status(item)

                messages.success(request, 'Claim approved successfully!')

        elif action == 'reject':

            claim.status = 'REJECTED'
            claim.save(update_fields=['status'])

            sync_item_status(item)

            messages.success(request, 'Claim rejected successfully!')

        else:
            messages.error(request, 'Invalid claim action.')

    return redirect('claims_list')


# Confirm Item Return
@login_required
def confirm_return(request, id):

    if request.method != 'POST':
        return redirect('claims_list')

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

        if item.status in ['RETURNED', 'RECEIVED', 'CLOSED']:
            messages.info(request, 'This return is already completed or closed.')
            return redirect('claims_list')

        if request.user == claim.claimant:

            if claim.claimant_confirmed:
                messages.info(request, 'You have already confirmed the return.')
                return redirect('claims_list')

            claim.claimant_confirmed = True

        elif request.user == item.user:

            if claim.finder_confirmed:
                messages.info(request, 'You have already confirmed the return.')
                return redirect('claims_list')

            claim.finder_confirmed = True

        else:
            messages.error(request, 'You are not authorized to confirm this return.')
            return redirect('claims_list')

        claim.save(
            update_fields=[
                'claimant_confirmed',
                'finder_confirmed'
            ]
        )

        if claim.claimant_confirmed and claim.finder_confirmed:

            item.status = 'RETURNED'
            item.save(update_fields=['status', 'updated_at'])

            lost_item = claim.lost_item

            if (
                lost_item
                and lost_item.user == claim.claimant
                and lost_item.item_type == 'LOST'
            ):
                lost_item.status = 'RECEIVED'
                lost_item.save(update_fields=['status', 'updated_at'])

            messages.success(request, 'Item return confirmed by both users!')

        else:
            messages.success(request, 'Your confirmation has been recorded.')

    return redirect('claims_list')


# Edit Item
@login_required
def edit_item(request, id):

    item = get_object_or_404(Item, id=id)

    if item.user != request.user:
        messages.error(request, 'You are not allowed to edit this item.')
        return redirect('item_detail', id=item.id)

    if item.status in ['RETURNED', 'RECEIVED', 'CLOSED']:
        messages.error(request, 'This item cannot be edited.')
        return redirect('item_detail', id=item.id)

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
        form = ItemForm(request.POST, request.FILES, instance=item)

        if form.is_valid():
            form.save()
            messages.success(request, 'Item updated successfully!')
            return redirect('item_detail', id=item.id)

    else:
        form = ItemForm(instance=item)

    return render(
        request,
        'item_pages/edit_item.html',
        {'form': form, 'item': item}
    )


# Delete Item
@login_required
def delete_item(request, id):

    item = get_object_or_404(Item, id=id)

    if item.user != request.user:
        messages.error(request, 'You are not allowed to delete this item.')
        return redirect('item_detail', id=item.id)

    if request.method == 'POST':

        active_claim = Claim.objects.filter(
            item=item,
            status__in=['PENDING', 'APPROVED']
        ).exists()

        if active_claim:
            messages.error(
                request,
                'This item cannot be deleted because it has an active claim.'
            )
            return redirect('item_detail', id=item.id)

        item_type = item.item_type
        item.delete()

        messages.success(request, 'Item deleted successfully!')

        if item_type == 'LOST':
            return redirect('lost_item_list')

        return redirect('found_item_list')

    return render(
        request,
        'item_pages/delete_item.html',
        {'item': item}
    )


# Submit Feedback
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
            {'success': 'Your feedback has been submitted successfully!'}
        )

    return render(request, 'item_pages/submit_feedback.html')
