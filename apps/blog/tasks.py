from celery import shared_task

from django.core.mail import send_mail 

from apps.blog.constants import NEW_COMMENT_MESSAGE, NEW_COMMENT_SUBJECT
from apps.blog.models import Comment 

@shared_task
def send_new_comment_email(comment_id: int) -> None:
    comment = (
        Comment.objects 
        .select_related('author', 'post__author')
        .filter(pk=comment_id)
        .first()
    )
    if comment is None:
        return
    post = comment.post
    if comment.author_id == post.author_id:
        return 
    send_email (
        subject = NEW_COMMENT_SUBJECT.format(title=post.title),
        message = NEW_COMMENT_MESSAGE.format(
            author=comment.author.get_full_name(),
            body=comment.body,
        ),
        from_email=None,
        recipent_list=[post.author.email],
    )