"""Team compatibility, ownership, capability reporting and real-event smoke gates."""
from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tomllib
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _helpers import REPO_ROOT, copy_repo, render, scratch_dir, validate
import yaml


def module(name, script):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / 'scripts/agent-framework' / script)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


class TeamRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = scratch_dir()
        self.repo = copy_repo(self.tmp / 'repo')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def set_team(self, team):
        path = self.repo / 'project.yaml'
        data = yaml.safe_load(path.read_text())
        data.setdefault('agent_framework', {})['team'] = team
        path.write_text(yaml.safe_dump(data, sort_keys=False))

    def test_team_config_named_agents_and_model_inheritance(self):
        self.set_team({'default_mode': 'advise', 'max_parallel_workers': 2})
        result = render(self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        config = tomllib.loads((self.repo / '.codex/config.toml').read_text())
        self.assertEqual(config['agents']['max_concurrent_threads_per_session'], 2)
        for path in (self.repo / '.codex/agents').glob('*.toml'):
            data = tomllib.loads(path.read_text())
            self.assertEqual(data['name'], path.stem)
            self.assertTrue(data['description'])
            self.assertIn('may_delegate', data['developer_instructions'])
            self.assertNotIn('model', data)
            self.assertNotIn('model_reasoning_effort', data)
            self.assertNotIn('select the model per the delegation policy tiering rules', data['developer_instructions'])
        for path in (self.repo / '.claude/agents').glob('*.md'):
            frontmatter = path.read_text().split('---')[1]
            self.assertEqual(yaml.safe_load(frontmatter)['model'], 'inherit')

    def test_opted_in_coordinator_keeps_routine_edits_direct_and_complex_review_separate(self):
        self.set_team({'default_mode': 'advise', 'max_parallel_workers': 2, 'codex_model_routing': True})
        result = render(self.repo)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        codex_role = self.repo / '.codex/agents/orchestrator.toml'
        metadata = tomllib.loads(codex_role.read_text())
        self.assertIn('assigns substantial implementation and review to separate agents', metadata['description'])
        instructions = ' '.join(metadata['developer_instructions'].split())
        self.assertIn('In team-configured interactive execution', instructions)
        self.assertIn('delegate approved new features and implementation requiring independent review', instructions)
        self.assertIn('including complex or risky changes, to an appropriate writer, followed by a separate reviewer',
                      instructions)
        self.assertIn('If either is unavailable, report the blocker and keep the gate open', instructions)
        self.assertIn('Handle advice and routine low-risk edits directly, including code fixes', instructions)
        self.assertIn('apply Codex model routing to select the model and effort for delegated work', instructions)

        canonical = self.repo / 'agent-framework/canonical'
        operating = (canonical / 'operating-instructions.md').read_text()
        entrypoint = (self.repo / 'AGENTS.md').read_text()
        self.assertIn('agent-framework/canonical/operating-instructions.md', entrypoint)
        self.assertIn('Handle advice and routine low-risk edits directly, including code fixes', operating)
        self.assertIn('including complex or risky changes, to a writer and then a separate reviewer', operating)

        codex_policy = (canonical / 'policies/delegation-policy.md').read_text().split('### Codex model routing', 1)[1]
        codex_policy = ' '.join(codex_policy.split('## Severity ladder', 1)[0].split())
        self.assertIn('handles advice and routine low-risk edits directly, including code fixes, with this option enabled',
                      codex_policy)
        self.assertIn('including complex or risky changes, to a writer and then a separate reviewer', codex_policy)
        self.assertIn('Bounded delegated implementation with clear ownership and focused checks | `gpt-6.1-terra`',
                      codex_policy)
        self.assertIn('Separate reviewer when the existing gates require one | `gpt-6.2-sol`', codex_policy)
        self.assertNotIn('This includes routine code fixes', codex_policy)

        for root in ('.agents/skills', '.claude/skills'):
            with self.subTest(root=root):
                apple_team = self.repo / root / 'apple-team'
                skill = (apple_team / 'SKILL.md').read_text()
                routing = (apple_team / 'references/routing.md').read_text()
                self.assertIn('handles advice and routine low-risk edits directly, including code fixes', skill)
                self.assertIn('to select models for delegated work in opted-in interactive Codex execution', skill)
                self.assertIn('Handle advice, a typo or a routine low-risk code fix directly', routing)
                self.assertIn('changes, require a writer and a separate reviewer', routing)

    def test_codex_model_routing_is_opt_in_and_does_not_pin_models(self):
        checker = module('team_model_routing', 'check-team.py')
        for settings, enabled in (({}, False), ({'codex_model_routing': False}, False),
                                  ({'codex_model_routing': True}, True)):
            with self.subTest(settings=settings):
                self.set_team(settings)
                result = render(self.repo)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                with mock.patch.object(checker.shutil, 'which', return_value=None):
                    preflight = checker.preflight(self.repo)
                self.assertEqual(preflight['structural'], 'PASS', preflight['errors'])
                self.assertIs(preflight['checks']['team']['settings']['codex_model_routing'], enabled)
                entrypoint = (self.repo / 'AGENTS.md').read_text()
                self.assertIn('follow the Codex model routing section', entrypoint)
                self.assertIn('`agent-framework/canonical/policies/delegation-policy.md` when', entrypoint)
                self.assertIn("`agent_framework.team.codex_model_routing` is `true`", entrypoint)
                for name in ('orchestrator', 'implementation-engineer', 'code-reviewer'):
                    role = tomllib.loads((self.repo / '.codex/agents' / f'{name}.toml').read_text())
                    self.assertNotIn('model', role)
                    self.assertNotIn('model_reasoning_effort', role)
                config = tomllib.loads((self.repo / '.codex/config.toml').read_text())
                self.assertNotIn('model', config)
                self.assertNotIn('default_subagent_model', config['agents'])

    def test_legacy_missing_team_retains_existing_concurrency_and_claude_tiering(self):
        path = self.repo / 'project.yaml'
        data = yaml.safe_load(path.read_text())
        data.setdefault('agent_framework', {}).pop('team', None)
        path.write_text(yaml.safe_dump(data))
        self.assertEqual(render(self.repo).returncode, 0)
        config = tomllib.loads((self.repo / '.codex/config.toml').read_text())
        self.assertNotIn('agents', config)
        role = (self.repo / '.claude/agents/code-reviewer.md').read_text().split('---')[1]
        self.assertIn(yaml.safe_load(role)['model'], ('opus', 'sonnet', 'haiku'))

    def test_invalid_team_rejected_before_writes_and_by_validator(self):
        for team in ({'default_mode': 'unknown'}, {'max_parallel_workers': 0}, {'max_parallel_workers': 4},
                     {'max_parallel_workers': True}, {'max_parallel_workers': 1.5}, None, {'unexpected': True},
                     {'codex_model_routing': 'true'}, {'codex_model_routing': 1}, {'codex_model_routing': None}):
            with self.subTest(team=team):
                self.set_team(team)
                config = (self.repo / '.codex/config.toml').read_bytes()
                entrypoint = (self.repo / 'AGENTS.md').read_bytes()
                result = render(self.repo)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual((self.repo / '.codex/config.toml').read_bytes(), config)
                self.assertEqual((self.repo / 'AGENTS.md').read_bytes(), entrypoint)
                checked = validate(self.repo)
                self.assertNotEqual(checked.returncode, 0)
                self.assertIn('agent_framework.team', checked.stdout)

    def test_local_codex_overrides_preserved_by_refusal(self):
        self.assertEqual(render(self.repo).returncode, 0)
        path = self.repo / '.codex/config.toml'
        content = path.read_text() + '\nmodel = "local-override"\n'
        path.write_text(content)
        result = render(self.repo)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(path.read_text(), content)
        self.assertIn('locally modified Codex overrides', result.stderr)

    def test_unmanaged_local_codex_agent_preserved(self):
        path = self.repo / '.codex/agents/local.toml'
        content = 'name="local"\ndescription="local role"\ndeveloper_instructions="read only"\n'
        path.write_text(content)
        self.assertEqual(render(self.repo).returncode, 0)
        self.assertEqual(path.read_text(), content)

    def test_validator_requires_native_named_fields(self):
        path = self.repo / '.codex/agents/code-reviewer.toml'
        path.write_text('name="code-reviewer"\ndescription="review"\n')
        result = validate(self.repo)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('requires a non-empty developer_instructions', result.stdout)

    def test_preflight_no_mutations_and_malformed_report(self):
        checker = module('team_checker', 'check-team.py')
        with mock.patch.object(checker, 'probe', return_value={'status':'UNAVAILABLE'}), mock.patch.object(checker.shutil,'which',return_value=None):
            before = (self.repo / '.codex/config.toml').read_bytes()
            report = checker.preflight(self.repo)
            self.assertEqual(report['native_execution'], 'NOT RUN')
            self.assertEqual(before, (self.repo / '.codex/config.toml').read_bytes())
            path = self.repo / 'project.yaml'
            path.write_text('agent_framework: [ invalid')
            report = checker.preflight(self.repo)
            self.assertEqual(report['structural'], 'FAIL')
            role = self.repo / '.codex/agents/code-reviewer.toml'
            role.write_text('broken = [')
            report = checker.preflight(self.repo)
            self.assertEqual(report['checks']['agents']['status'], 'FAIL')

    def test_preflight_requires_all_managed_roles_and_permits_local_roles(self):
        checker = module('team_role_coverage', 'check-team.py')
        roles = self.repo / '.codex/agents'
        (roles / 'local.toml').write_text('name="local"\ndescription="local role"\ndeveloper_instructions="read only"\n')
        with mock.patch.object(checker.shutil, 'which', return_value=None):
            report = checker.preflight(self.repo)
            self.assertEqual(report['checks']['agents']['status'], 'PASS', report['errors'])
            (roles / 'code-reviewer.toml').unlink()
            report = checker.preflight(self.repo)
        self.assertEqual(report['structural'], 'FAIL')
        self.assertEqual(report['checks']['agents']['status'], 'FAIL')
        self.assertIn('missing named agent: code-reviewer', report['errors'])

    def test_native_preflight_checks_the_auto_loaded_entrypoint_route(self):
        checker = module('team_entrypoint', 'check-team.py')
        entrypoint = (self.repo / 'AGENTS.md').read_text()
        route = 'Before any work, read `agent-framework/canonical/operating-instructions.md`.'
        for prompt, expected in ((entrypoint, 'PASS'), (entrypoint.replace(route, ''), 'FAIL')):
            with self.subTest(expected=expected), \
                 mock.patch.object(checker.shutil, 'which', side_effect=lambda name: name if name == 'codex' else None), \
                 mock.patch.object(checker, 'probe', return_value={'status': 'PASS', 'stdout': prompt}):
                report = checker.preflight(self.repo, native_probe=True)
                self.assertEqual(report['checks']['main_context']['status'], expected)

    def test_session_inventory_separates_configuration_and_availability_without_secrets(self):
        checker = module('team_inventory', 'check-team.py')
        payload = {'config/read': {'config': {'web_search': 'live', 'mcp_servers': {
            'docs': {'url': 'https://invalid/?token=PRIVATE', 'http_headers': {'Authorization': 'SECRET'}}}}},
            'mcpServerStatus/list': {'data': [
                {'name': 'docs', 'runtimeStatus': 'connected', 'authStatus': 'oAuth', 'tools': {'fetch_docs': {'secret': 'PRIVATE'}}},
                {'name': 'offline', 'runtimeStatus': 'failed', 'authStatus': 'unknown', 'tools': {'cached_tool': {}}}], 'nextCursor': None}}
        transport = mock.Mock()
        transport.run_appserver.return_value = checker.subprocess.CompletedProcess([], 0, json.dumps(payload), '')
        with mock.patch.object(checker, 'smoke_tools', return_value=transport):
            report = checker.session_inventory('/unused', self.repo)
        self.assertEqual(report['mcp_servers'][0]['available_tools'], ['fetch_docs'])
        self.assertEqual(report['mcp_servers'][1]['available_tools'], [])
        self.assertEqual(report['web_search']['available'], 'NOT VERIFIED')
        self.assertEqual(report['web_search']['live_retrieval'], 'NOT RUN')
        self.assertNotIn('SECRET', json.dumps(report))
        self.assertNotIn('PRIVATE', json.dumps(report))
        self.assertNotIn('http_headers', json.dumps(report))

    def test_final_prose_empty_tools_and_error_results_do_not_prove_retrieval(self):
        checker = module('team_retrieval', 'check-team.py')
        source = ('https://learn.chatgpt.com/docs/agent-configuration/subagents\n# Subagents\n'
                  'Every standalone custom agent file must define name, description, and developer_instructions. '
                  'These fields identify the custom agent, explain when to use it, and supply its behavioral instructions.')
        def event(item):
            return {'method': 'item/completed', 'params': {'item': item}}
        self.assertEqual(checker.retrieval_evidence([event({'type': 'agentMessage', 'text': source})])['status'], 'NOT VERIFIED')
        item = {'type': 'mcpToolCall', 'status': 'completed', 'server': 'docs', 'tool': 'fetch_docs',
                'result': {'content': [{'type': 'text', 'text': source}]}}
        self.assertEqual(checker.retrieval_evidence([event(item)])['status'], 'VERIFIED')
        item['tool'] = 'search_docs'
        self.assertEqual(checker.retrieval_evidence([event(item)])['status'], 'NOT VERIFIED')
        item['tool'] = 'fetch_docs'
        item['result']['isError'] = True
        self.assertEqual(checker.retrieval_evidence([event(item)])['status'], 'NOT VERIFIED')
        item['result'] = {'content': []}
        self.assertEqual(checker.retrieval_evidence([event(item)])['status'], 'NOT VERIFIED')

    def test_search_metadata_cannot_certify_page_retrieval(self):
        checker = module('team_retrieval_metadata', 'check-team.py')
        metadata = {'results': [{'url': 'https://learn.chatgpt.com/docs/agent-configuration/subagents',
                    'title': 'Standalone subagents configuration',
                    'snippet': 'Standalone custom agents have name, description, developer_instructions. Search index excerpt only; the source page has not been retrieved.',
                    'score': 0.94}]}
        item = {'type': 'mcpToolCall', 'status': 'completed', 'server': 'docs',
                'tool': 'retrieve_search_results', 'result': {'content': [{'type': 'text', 'text': json.dumps(metadata)}]}}
        def evidence():
            return checker.retrieval_evidence([{'method': 'item/completed', 'params': {'item': item}}])['status']
        self.assertEqual(evidence(), 'NOT VERIFIED')
        # A known page tool returning search metadata is also insufficient.
        item['tool'] = 'fetch_openai_doc'
        self.assertEqual(evidence(), 'NOT VERIFIED')
        document = {'url': metadata['results'][0]['url'], 'markdown': '# Subagents\n\nEvery standalone custom agent defines name, description, and developer_instructions.\n'}
        item['result']['content'][0]['text'] = json.dumps(document)
        self.assertEqual(evidence(), 'VERIFIED')
        document['markdown'] = 'Standalone custom agents have name, description, and developer_instructions.'
        item['result']['content'][0]['text'] = json.dumps(document)
        self.assertEqual(evidence(), 'NOT VERIFIED')

    def test_retrieved_page_requires_explicit_exact_official_origin(self):
        checker = module('team_retrieval_origin', 'check-team.py')
        official = 'https://learn.chatgpt.com/docs/agent-configuration/subagents'
        body = '# Subagents\nEvery standalone custom agent defines name, description and developer_instructions.'
        item = {'type': 'mcpToolCall', 'status': 'completed', 'server': 'docs', 'tool': 'fetch_openai_doc',
                'result': {'content': [{'type': 'text', 'text': ''}]}}
        def evidence(text):
            item['result']['content'][0]['text'] = text
            return checker.retrieval_evidence([{'method': 'item/completed', 'params': {'item': item}}])['status']
        self.assertEqual(evidence(json.dumps({'url': official, 'markdown': body})), 'VERIFIED')
        for url in ('https://attacker.invalid/learn.chatgpt.com/docs/agent-configuration/subagents',
                    'https://attacker.invalid/?source=' + official,
                    'https://learn.chatgpt.com/?source=' + official,
                    'http://learn.chatgpt.com/docs/agent-configuration/subagents'):
            with self.subTest(url=url):
                self.assertEqual(evidence(json.dumps({'url': url, 'markdown': body})), 'NOT VERIFIED')
        self.assertEqual(evidence(body + '\nRelated documentation: ' + official), 'NOT VERIFIED')
        self.assertEqual(evidence('Source: ' + official + '\n' + body), 'VERIFIED')

    def test_session_query_does_not_start_model_turn_or_expose_failed_trace(self):
        smoke = module('team_query_transport', 'smoke-team.py')
        process = mock.Mock()
        process.stdin = io.StringIO()
        process.stdout = io.StringIO('\n'.join(json.dumps(message) for message in [
            {'id': 1, 'result': {}}, {'id': 2, 'result': {'thread': {'id': 'ephemeral'}}},
            {'id': 3, 'result': {'data': []}},
        ]) + '\n')
        process.stderr = io.StringIO('')
        fixture = self.repo / 'project.with spaces'
        with mock.patch.object(smoke.subprocess, 'Popen', return_value=process) as launch, mock.patch.object(smoke, 'stop_process_group'):
            smoke.run_appserver('/unused', fixture, None, 5, queries=[{'method': 'mcpServerStatus/list', 'thread_scoped': True}])
        override = launch.call_args.args[0][-1]
        self.assertTrue(override.startswith('projects='), override)
        self.assertEqual(tomllib.loads(override), {'projects': {str(fixture): {'trust_level': 'trusted'}}})
        requests = [json.loads(line) for line in process.stdin.getvalue().splitlines()]
        self.assertNotIn('turn/start', [request.get('method') for request in requests])
        start = next(request for request in requests if request.get('method') == 'thread/start')
        self.assertTrue(start['params']['ephemeral'])
        self.assertEqual(start['params']['sandbox'], 'read-only')
        process.stdout = io.StringIO('{"private":"SECRET"}\n')
        process.stderr = io.StringIO('private SECRET')
        with mock.patch.object(smoke.subprocess, 'Popen', return_value=process), mock.patch.object(smoke, 'stop_process_group'):
            with self.assertRaises(RuntimeError) as raised:
                smoke.run_appserver('/unused', self.repo, None, 5, queries=[])
        self.assertEqual(raised.exception.output, '')
        self.assertEqual(raised.exception.stderr, '')

    def test_smoke_requires_real_events_not_narrative(self):
        smoke = module('team_smoke', 'smoke-team.py')
        events = [{'type':'item.completed','item': {'type':'agent_message','text':'I spawned and waited. marker'}},
                  {'type':'turn.completed'}]
        report = smoke.verify_events(events, ['marker'])
        self.assertFalse(report['real_spawn'])
        self.assertFalse(report['real_wait'])
        events += [{'type':'item.completed','item': {'id':'one','type':'collab_tool_call','tool':'spawn_agent',
                    'status':'completed','receiver_thread_ids':['worker'],'model':None}},
                   {'type':'item.completed','item': {'id':'two','type':'collab_tool_call','tool':'wait','status':'completed'}}]
        report = smoke.verify_events(events,['marker'])
        self.assertTrue(report['real_spawn'])
        self.assertTrue(report['real_wait'])
        self.assertEqual(report['explicit_model_overrides'], [])
        self.assertEqual(report['spawned_receiver_ids'], ['worker'])
        self.assertFalse(report['workers_completed'])
        events[-1]['item']['agents_states'] = {'worker': {'status':'errored','message':'marker'}}
        report = smoke.verify_events(events, ['marker'])
        self.assertFalse(report['workers_completed'])
        self.assertFalse(report['role_instruction_propagation'])
        events[-1]['item']['agents_states'] = {'worker': {'status':'completed','message':'marker'}}
        report = smoke.verify_events(events, ['marker'])
        self.assertTrue(report['workers_completed'])
        self.assertTrue(report['role_instruction_propagation'])
        self.assertEqual(report['completed_worker_ids'], ['worker'])

    def test_raw_appserver_correlates_actual_child_and_rejects_failed_terminal(self):
        smoke = module('team_smoke_raw', 'smoke-team.py')
        events = [
            {'id':2,'result':{'thread':{'id':'main'}}},
            {'method':'rawResponseItem/completed','params':{'item':{'type':'function_call','name':'spawn_agent','call_id':'spawn','arguments':'{"task_name":"reviewer","agent_type":"default"}'}}},
            {'method':'item/completed','params':{'threadId':'main','item':{'type':'subAgentActivity','kind':'started','id':'spawn','agentThreadId':'reviewer'}}},
            {'method':'turn/completed','params':{'threadId':'reviewer','turn':{'id':'child-turn','status':'completed','items':[{'type':'agentMessage','text':'marker'}]}}},
            {'method':'item/completed','params':{'item':{'type':'collabAgentToolCall','tool':'wait','status':'completed','agentsStates':{},'receiverThreadIds':[]}}},
            {'method':'turn/completed','params':{'threadId':'main','turn':{'status':'completed'}}},
        ]
        result = smoke.verify_events(events,['marker'])
        self.assertTrue(result['real_spawn'])
        self.assertTrue(result['workers_completed'])
        self.assertTrue(result['role_instruction_propagation'])
        self.assertEqual(result['completed_worker_ids'],['reviewer'])
        self.assertFalse(smoke.verify_events(events,['marker'],{'code-reviewer':'marker'})['role_instruction_propagation'])
        events[2]['params']['item']['agentPath'] = '/root/code_reviewer'
        self.assertTrue(smoke.verify_events(events,['marker'],{'code-reviewer':'marker'})['role_instruction_propagation'])
        events[3]['params']['turn']['status'] = 'failed'
        result = smoke.verify_events(events,['marker'])
        self.assertFalse(result['workers_completed'])
        self.assertFalse(result['role_instruction_propagation'])
        events[3]['params']['turn']['status'] = 'completed'
        events[-1]['params']['turn']['status'] = 'failed'
        self.assertFalse(smoke.verify_events(events,['marker'])['turn_completed'])

    def test_review_sequence_is_specific_to_author_role_and_final_author_completion(self):
        smoke = module('team_smoke_sequence', 'smoke-team.py')
        def spawned(worker, role):
            return {'method':'item/completed','params':{'item':{'type':'subAgentActivity','kind':'started','id':worker,'agentThreadId':worker,'agentPath':'/root/'+role}}}
        def completed(worker, marker):
            return {'method':'turn/completed','params':{'threadId':worker,'turn':{'id':worker+'-done','status':'completed','items':[{'type':'agentMessage','text':marker}]}}}
        reversed_events = [spawned('reviewer','code_reviewer'),completed('reviewer','review_marker'),
                           spawned('author','implementation_engineer'),completed('author','author_marker')]
        roles = {'implementation-engineer':'author_marker','code-reviewer':'review_marker'}
        self.assertFalse(smoke.verify_events(reversed_events,list(roles.values()),roles)['independent_review_sequence'])
        correct_events = [spawned('author','implementation_engineer'),completed('author','author_marker'),
                          spawned('reviewer','code_reviewer'),completed('reviewer','review_marker')]
        self.assertTrue(smoke.verify_events(correct_events,list(roles.values()),roles)['independent_review_sequence'])
        self_review_events = correct_events[:2] + [
            spawned('author', 'code_reviewer'), completed('author', 'author_marker review_marker')
        ]
        self.assertFalse(smoke.verify_events(self_review_events, list(roles.values()), roles)['independent_review_sequence'])
        correct_events += [{'type':'item.completed','item':{'type':'collab_tool_call','tool':'wait','status':'completed',
                            'agents_states':{'author':{'status':'completed','message':'author_marker'}}}}]
        self.assertTrue(smoke.verify_events(correct_events,list(roles.values()),roles)['independent_review_sequence'])
        same_worker_rework = completed('author','author_marker')
        same_worker_rework['params']['turn']['id'] = 'second-author-turn'
        self.assertFalse(smoke.verify_events(correct_events + [same_worker_rework],list(roles.values()),roles)['independent_review_sequence'])
        correct_events += [spawned('rework','implementation_engineer'),completed('rework','author_marker')]
        self.assertFalse(smoke.verify_events(correct_events,list(roles.values()),roles)['independent_review_sequence'])

    def test_native_agent_type_takes_precedence_over_the_task_name(self):
        smoke = module('team_smoke_role_metadata', 'smoke-team.py')

        def events_for(worker, task_name, role, marker):
            spawn_call = {'type': 'function_call', 'name': 'spawn_agent', 'call_id': worker,
                          'arguments': json.dumps({'agent_type': role, 'task_name': task_name})}
            started = {'type': 'subAgentActivity', 'kind': 'started', 'id': worker,
                       'agentThreadId': worker, 'agentPath': '/root/' + task_name}
            completed = {'id': worker + '-turn', 'status': 'completed',
                         'items': [{'type': 'agentMessage', 'text': marker}]}
            return [
                {'method': 'rawResponseItem/completed', 'params': {'item': spawn_call}},
                {'method': 'item/completed', 'params': {'item': started}},
                {'method': 'turn/completed', 'params': {'threadId': worker, 'turn': completed}},
            ]

        roles = {'implementation-engineer': 'author_marker', 'code-reviewer': 'review_marker'}
        author = events_for('author', 'implement-currency', 'implementation-engineer', 'author_marker')
        reviewer = events_for('reviewer', 'review-currency', 'code-reviewer', 'review_marker')
        proof = smoke.verify_events(author + reviewer, [])
        self.assertTrue(proof['independent_review_sequence'])
        self.assertEqual(proof['roles_observed'], sorted(roles))
        self.assertTrue(smoke.verify_events(author + reviewer, list(roles.values()), roles)['role_instruction_propagation'])

        misleading = events_for('reviewer', 'code-reviewer', 'qa-test-engineer', 'review_marker')
        proof = smoke.verify_events(author + misleading, list(roles.values()), roles)
        self.assertFalse(proof['role_instruction_propagation'])
        self.assertFalse(proof['independent_review_sequence'])

    def test_generic_marker_success_does_not_prove_native_named_discovery(self):
        smoke = module('team_smoke_named', 'smoke-team.py')
        result = {'scenario':'advise','status':'PASS','evidence':{'agent_types_observed':['default']}}
        self.assertFalse(smoke.named_discovery_verified([result]))
        result['evidence']['agent_types_observed'] = []
        self.assertFalse(smoke.named_discovery_verified([result]))
        result['evidence']['agent_types_observed'] = ['code-reviewer']
        self.assertTrue(smoke.named_discovery_verified([result]))

    def test_bounded_process_cleanup_on_interrupt_and_timeout(self):
        smoke = module('team_smoke_cleanup', 'smoke-team.py')
        for failure in (KeyboardInterrupt(), smoke.subprocess.TimeoutExpired(['fixture'], 1)):
            with self.subTest(failure=type(failure).__name__):
                process = mock.Mock()
                process.communicate.side_effect = failure
                with mock.patch.object(smoke.subprocess, 'Popen', return_value=process), mock.patch.object(smoke, 'stop_process_group') as cleanup:
                    with self.assertRaises(type(failure)):
                        smoke.run_bounded(['fixture'], 1)
                    cleanup.assert_called_once_with(process)

    def test_source_digest_excludes_ignored_artifacts(self):
        smoke = module('team_smoke_digest', 'smoke-team.py')
        repo = self.tmp / 'small-git'
        repo.mkdir()
        smoke.subprocess.run(['git','init','-q',str(repo)], check=True)
        (repo / '.gitignore').write_text('artifacts/\n')
        (repo / 'source.py').write_text('value = 1\n')
        before = smoke.source_digest(repo)
        (repo / 'artifacts').mkdir()
        (repo / 'artifacts/private.log').write_text('ignored runtime data')
        self.assertEqual(smoke.source_digest(repo), before)
        (repo / 'source.py').write_text('value = 2\n')
        self.assertNotEqual(smoke.source_digest(repo), before)


if __name__ == '__main__':
    unittest.main()
