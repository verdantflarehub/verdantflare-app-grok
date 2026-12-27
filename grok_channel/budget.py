"""Read-only tariff inquiry over the same effective catalog as execution."""
from .execution import ASPECTS, VIDEO_ASPECTS


def options(operation):
    if operation == 'video.generate':
        return dict(duration_seconds=list(range(1, 16)), resolution=['480p', '720p'],
                    aspect_ratio=sorted(VIDEO_ASPECTS), reference_count=list(range(8)),
                    mode=['text_to_video', 'image_to_video', 'reference_to_video'])
    result = dict(resolution=['1k', '2k'])
    if operation == 'image.generate':
        result['aspect_ratio'] = sorted(ASPECTS)
    return result


def inquiry(value, caller, catalog):
    def error(code, field=None, status=422):
        detail = {'code': code}
        if field:
            detail['field'] = field
        return {'error': detail}, status

    action = value.get('action')
    if action not in ('list', 'quote'):
        return error('invalid_argument', 'action')
    required = ['action', 'operation']
    if action == 'quote':
        required.extend(['model_id', 'count', 'spec'])
    for key in required:
        if key not in value:
            return error('invalid_argument', key)
    if set(value) - set(required):
        return error('unsupported_parameter', 'request')
    op = value['operation']
    if op not in ('image.generate', 'image.edit', 'video.generate'):
        return error('capability_not_supported', status=400)
    if caller != op.split('.')[0] + '-mcp':
        return error('forbidden', status=403)
    models = sorted({row['model_id'] for row in catalog['capabilities']
                     if row['operation'] == op and row['execution_state'] == 'enabled'})
    choices = options(op)
    if action == 'list':
        return dict(source='grok', models=[
            dict(model_id=model, operation=op, unit='USD', **choices) for model in models]), 200
    if not isinstance(value['model_id'], str) or not value['model_id']:
        return error('invalid_argument', 'model_id')
    if value['model_id'] not in models:
        return error('capability_not_supported', status=400)
    if type(value['count']) is not int or value['count'] < 1:
        return error('invalid_argument', 'count')
    spec = value['spec']
    if not isinstance(spec, dict):
        return error('invalid_argument', 'spec')
    for key, selection in spec.items():
        if key not in choices:
            return error('unsupported_parameter', 'spec')
        if type(selection) is not type(choices[key][0]) or selection not in choices[key]:
            return error('invalid_argument', 'spec.' + key)
    # No verified USD tariff is installed. Balance and historical charges are not prices.
    return dict(source='grok', model_id=value['model_id'], operation=op, count=value['count'],
                unit='USD', amount=None, status='unknown', reason='rate_unknown'), 200
