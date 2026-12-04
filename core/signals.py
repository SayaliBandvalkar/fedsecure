from django.db.models.signals import post_save


def auto_start_training(sender, instance, created, **kwargs):
    """
    Runs federated training when a TrainingSession is created with status 'pending'
    (e.g. from the Django admin panel).

    Sessions created by the web UI/API start as 'running' and run their own
    simulation, so they are skipped here; otherwise training would run twice.
    """
    if not created or instance.status != 'pending':
        return

    from .federated import run_federated_simulation

    instance.status = 'running'
    instance.save(update_fields=['status'])

    # run_federated_simulation marks the session completed (or failed) itself.
    run_federated_simulation(num_rounds=instance.total_rounds, session_id=instance.id)


def connect_training_signal():
    from .models import TrainingSession
    post_save.connect(auto_start_training, sender=TrainingSession)
