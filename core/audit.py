from core.models import AuditEvent


def record_event(*, actor=None, action, target=None):
    target_type = target.__class__.__name__[:80] if target is not None else ""
    target_id = getattr(target, "pk", None) if target is not None else None
    return AuditEvent.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action[:80],
        target_type=target_type,
        target_id=target_id,
    )
