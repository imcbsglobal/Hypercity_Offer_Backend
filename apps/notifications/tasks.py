import re

from django.utils import timezone
from django.conf import settings
from .models import Notification, UserNotification
from .fcm import send_bulk_push
from apps.accounts.models import User
from apps.offers.models import Offer
from apps.invoices.models import Invoice


def notification_image_url(notification):
    if not notification.image:
        return ''

    image_url = notification.image.url
    if image_url.startswith(('http://', 'https://')):
        return image_url
    if not settings.PUBLIC_BASE_URL:
        return ''
    return f"{settings.PUBLIC_BASE_URL}/{image_url.lstrip('/')}"


def _last_ten_digits(value):
    digits = re.sub(r'\D', '', str(value or ''))
    return digits[-10:] if len(digits) >= 10 else ''


def _find_user_for_phone(phone):
    digits = _last_ten_digits(phone)
    if not digits:
        return None

    direct_match = (
        User.objects.filter(is_active=True, phone=digits)
        .order_by('-date_joined')
        .first()
    )
    if direct_match:
        return direct_match

    for candidate in User.objects.filter(is_active=True).order_by('-date_joined').only('id', 'phone'):
        if _last_ten_digits(candidate.phone) == digits:
            return candidate
    return None


def _invoice_notification_body(invoice):
    parts = []
    if invoice.slno is not None:
        parts.append(f"Invoice #{invoice.slno}")
    if invoice.nettotal is not None:
        parts.append(f"₹{invoice.nettotal:,.2f}")
    if invoice.invdate:
        parts.append(invoice.invdate.strftime('%d %b %Y'))
    if not parts:
        return 'Your new invoice is ready to view.'
    return ' · '.join(parts)


def notify_invoice_uploaded(invoice_id):
    try:
        invoice = Invoice.objects.get(id=invoice_id)
    except Invoice.DoesNotExist:
        return {'push_sent': False, 'push_reason': 'invoice_not_found'}

    try:
        user = _find_user_for_phone(invoice.phone_number)
        if not user:
            return {'push_sent': False, 'push_reason': 'no_user'}

        notification = Notification.objects.create(
            title='New invoice available',
            body=_invoice_notification_body(invoice),
            type=Notification.Type.COMMON,
            target_user=user,
            linked_invoice=invoice,
            is_active=True,
        )
        result = send_notification_push(notification.id)
        result['notification_id'] = notification.id
        return result
    except Exception as exc:
        print(f"[Notifications] Failed to notify invoice {invoice_id}: {exc}")
        return {'push_sent': False, 'push_reason': 'error'}


def notify_new_offer(offer_id):
    try:
        offer = Offer.objects.get(id=offer_id)
    except Offer.DoesNotExist:
        return {'push_sent': False, 'push_reason': 'offer_not_found'}

    if not offer.is_active or offer.end_date < timezone.now():
        return {'push_sent': False, 'push_reason': 'offer_not_live'}

    try:
        notification = Notification.objects.create(
            title=offer.title,
            body=offer.description[:200] if offer.description else 'New offer available! Check it out.',
            image=offer.image,
            type=Notification.Type.OFFER,
            linked_offer=offer,
            is_active=True,
            created_by=offer.created_by,
        )
        result = send_notification_push(notification.id)
        result['notification_id'] = notification.id
        return result
    except Exception as exc:
        print(f"[Notifications] Failed to notify offer {offer_id}: {exc}")
        return {'push_sent': False, 'push_reason': 'error'}


def send_notification_push(notification_id):
    try:
        notif = Notification.objects.get(id=notification_id, is_active=True)
    except Notification.DoesNotExist:
        return {'push_sent': False, 'push_reason': 'notification_not_found', 'recipient_count': 0}

    if notif.target_user_id:
        users = User.objects.filter(id=notif.target_user_id, is_active=True)
    else:
        users = User.objects.filter(is_active=True).exclude(fcm_token='').exclude(fcm_token__isnull=True)
        if notif.target_branches.exists():
            users = users.filter(preferred_branches__in=notif.target_branches.all()).distinct()

    recipient_users = list(users)
    tokens = [u.fcm_token for u in recipient_users if u.fcm_token]
    print(f"[Notifications] Notification #{notif.id}: {len(tokens)} eligible FCM token(s).")

    data = {}
    if notif.type == 'OFFER' and notif.linked_offer_id:
        data['offer_id'] = str(notif.linked_offer_id)
    if notif.linked_invoice_id:
        invoice = notif.linked_invoice
        data.update({
            'type': 'invoice',
            'screen': 'invoice_detail',
            'invoice_id': str(invoice.id),
            'invoice_url': invoice.file_url or '',
            'slno': '' if invoice.slno is None else str(invoice.slno),
            'nettotal': '' if invoice.nettotal is None else str(invoice.nettotal),
            'invdate': invoice.invdate.isoformat() if invoice.invdate else '',
        })
    image_url = notification_image_url(notif)
    if image_url:
        data['image_url'] = image_url

    push_sent = False
    push_reason = 'sent'
    if tokens:
        send_bulk_push(tokens, notif.title, notif.body, data, image_url=image_url)
        push_sent = True
    else:
        push_reason = 'no_fcm_token' if recipient_users else 'no_recipients'
        print('[Notifications] Push skipped because no eligible users have an FCM token.')

    for user in recipient_users:
        UserNotification.objects.get_or_create(user=user, notification=notif)

    return {
        'push_sent': push_sent,
        'push_reason': push_reason,
        'recipient_count': len(recipient_users),
        'token_count': len(tokens),
    }

def activate_scheduled_offers():
    now = timezone.now()
    scheduled = Offer.objects.filter(
        is_active=False,
        start_date__lte=now,
        end_date__gte=now,
    )

    activated_count = 0
    for offer in scheduled:
        offer.is_active = True
        offer.save(update_fields=['is_active'])
        activated_count += 1

        branch_ids = list(offer.offerbranch_set.values_list('branch_id', flat=True))

        users = User.objects.exclude(fcm_token='').exclude(fcm_token__isnull=True)
        if branch_ids:
            users = users.filter(preferred_branches__in=branch_ids).distinct()

        tokens = list(users.values_list('fcm_token', flat=True))
        print(f"[Notifications] Offer #{offer.id}: {len(tokens)} eligible FCM token(s).")
        if not tokens:
            print('[Notifications] Offer push skipped because no eligible users have an FCM token.')
        notification = Notification.objects.create(
            title=offer.title,
            body=offer.description[:200] if offer.description else 'New offer available!',
            image=offer.image,
            type=Notification.Type.OFFER,
            linked_offer=offer,
            is_active=True,
            created_by=offer.created_by,
        )
        image_url = notification_image_url(notification)
        data = {'offer_id': str(offer.id)}
        if image_url:
            data['image_url'] = image_url
        if tokens:
            send_bulk_push(
                tokens,
                offer.title,
                offer.description[:100] if offer.description else 'New offer available!',
                data,
                image_url=image_url,
            )

        if branch_ids:
            notification.target_branches.set(branch_ids)
        for user in users:
            UserNotification.objects.get_or_create(user=user, notification=notification)

    return f"Activated {activated_count} scheduled offers"


def deactivate_expired_offers():
    now = timezone.now()
    expired = Offer.objects.filter(is_active=True, end_date__lte=now)
    count = expired.update(is_active=False)
    return f"Deactivated {count} expired offers"
