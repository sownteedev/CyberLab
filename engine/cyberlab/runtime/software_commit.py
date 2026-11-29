"""Isolated commit timeout and conservative recovery after a lost Docker reply."""

import logging
from uuid import uuid4

import docker
from docker.errors import APIError
from requests.exceptions import Timeout

from . import RuntimeFailure

COMMIT_TIMEOUT = 600
COMMIT_PREFIX = 'cyberlab-software-commit-'


class CommitUncertain(RuntimeFailure):
    pass


def pending_commits(client, scope):
    containers = client.containers.list(
        all=True, filters={'label': ['org.ptit.cyberlab.software.building=' + scope]})
    return [container for container in containers
            if container.name.startswith(COMMIT_PREFIX)
            and not (container.labels or {}).get('org.ptit.cyberlab.managed')]


def commit_image(client, container, conf):
    tag = uuid4().hex
    reference = 'cyberlab-software:' + tag
    with docker.APIClient(base_url='unix:///var/run/docker.sock',
                          version=client.api._version, timeout=COMMIT_TIMEOUT) as commit_client:
        container.rename(COMMIT_PREFIX + tag)
        try:
            result = commit_client.commit(container.id, repository='cyberlab-software', tag=tag, conf=conf)
        except APIError as error:
            logging.exception('Software image commit rejected: container=%s image=%s', container.id, reference)
            raise RuntimeFailure('Docker rejected software image commit; inspect daemon logs') from error
        except Exception as error:
            logging.exception('Software image commit reply lost: container=%s image=%s', container.id, reference)
            try:
                image = client.images.get(reference)
            except Exception:
                logging.warning('Commit outcome unresolved; retaining container=%s image=%s',
                                container.id, reference, exc_info=True)
                message = ('Software image commit timed out; administrator inspection required'
                           if isinstance(error, Timeout) else
                           'Software image commit connection failed; administrator inspection required')
                raise CommitUncertain(message) from error
            logging.warning('Recovered completed software image commit: %s', image.id)
            return image
        try:
            return client.images.get(result['Id'])
        except Exception as error:
            logging.exception('Cannot inspect committed software image: container=%s image=%s',
                              container.id, reference)
            raise CommitUncertain('Software image commit connection failed; administrator inspection required') from error
