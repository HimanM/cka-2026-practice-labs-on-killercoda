#!/usr/bin/env python3
"""CKA mocks. Python 3.8+ and kubectl. Only use in a disposable playground."""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
ROOT = HOME / 'cka-mock'
TMP = Path('/tmp')
NS = ['place','repair','pathlab','release-lab']
TOPICS = ['Placement','Application repair','Service traffic','Release handoff']
HOST = 'kubernetes.io/hostname'
PROMPTS = [
'Find the node running Pod cache and its hostname label. Add a nodeSelector for that hostname to Deployment index. Do not set nodeName or edit nodes.',
'Give Deployment near required Pod affinity for role=cache in its own namespace, using matchLabels and hostname topology. Do not hard-code a node.',
'Give Deployment front a preferred Pod anti-affinity term of weight 100 against app=front in its namespace, on hostname. Retain two replicas. They must be allowed to share one worker.',
'Add an Equal toleration to Deployment batch for dedicated=batch:NoSchedule. Do not create a taint.',
'Add a hostname topology spread constraint to front with maxSkew 1, ScheduleAnyway and matchLabels app=front. Preserve the earlier anti-affinity when doing the whole set.',
'Repair Service front in place. Keep its original cluster IP and type. Select only app=web and forward TCP 80 to numeric target 80. Test with a client.',
'Change mode ConfigMap key MODE to prod. Inject only that key as MODE into the nginx container of Deployment web via configMapKeyRef. No literal values. Verify the new environment.',
'Create Role observe with one rule for get and list on core Pods only. Bind it to ServiceAccount audit via RoleBinding audit-read. Confirm Pod list and denied Secret read.',
'Create NetworkPolicy web-in for app=web. Permit ingress only from role=client Pods in this namespace on TCP 80. Use matchLabels. Leave egress untouched. Test good and bad clients.',
'Set CPU request 100m and memory limit 128Mi on the nginx container of web. Retain the previous MODE reference when doing the full set. Verify the rollout.',
'Preserve the Service entry and its IP. Change its selector to app=echo only. Inspect the EndpointSlice. The numeric backend port is a separate task.',
'Keep entry on TCP 80 and set its numeric targetPort to 80. Verify the endpoint port and inspect backend readiness.',
'Create echo-in, ingress only. Select app=echo, allow only role=probe from the same namespace on TCP port 80. Use matchLabels. Preserve isolate.',
'Create Egress-only policy probe-out for role=probe. Use one rule allowing app=echo in the same namespace on TCP 80. Keep isolate. DNS is a separate rule in q15.',
'In probe-out allow role=probe to reach only Pods labeled k8s-app=kube-dns in kube-system on UDP and TCP 53. Use matchLabels and one combined peer. Keep the app=echo TCP 80 rule. Verify probe and outsider.',
'Install ./agent as beacon using lab.yaml in release-lab. Override image.tag as the string 1.28. Confirm two replicas and nginx:1.28. Do not uninstall between questions.',
'Upgrade beacon to nginx:1.29 using ./agent. Retain two replicas without passing lab.yaml again. Confirm that release revision two is deployed.',
'Save the manifest from beacon revision 2 as drill/base/app.yaml using helm get manifest. Add a kustomization.yaml referencing only app.yaml. Preserve original content, apart from whitespace and comments.',
'Create drill/audit using ../base. Set namespace audit, prefix audit- and three replicas. Render to /tmp/audit.yaml. Keep nginx:1.29. Do not create the overlay namespace or modify the live release.',
'Save an autoscaling/v2 HPA for Deployment beacon as /tmp/beacon-hpa.yaml. Name it beacon in release-lab. Use 2 to 7 replicas, CPU utilization 65% and scale-down stabilization 120 seconds. Validate without installing. Explain the missing CPU request.'
]
CHART = {'agent/Chart.yaml': 'apiVersion: v2\nname: agent\nversion: 0.1.0\nappVersion: "1.27"\n',
 'agent/templates/deploy.yaml': 'apiVersion: apps/v1\n'
                                'kind: Deployment\n'
                                'metadata:\n'
                                '  name: {{ .Release.Name }}\n'
                                '  namespace: {{ .Release.Namespace }}\n'
                                'spec:\n'
                                '  replicas: {{ .Values.replicas }}\n'
                                '  selector:\n'
                                '    matchLabels:\n'
                                '      app: {{ .Release.Name }}\n'
                                '  template:\n'
                                '    metadata:\n'
                                '      labels:\n'
                                '        app: {{ .Release.Name }}\n'
                                '    spec:\n'
                                '      containers:\n'
                                '        - name: app\n'
                                '          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"\n'
                                '          ports:\n'
                                '            - containerPort: 80\n',
 'agent/values.yaml': 'replicas: 1\nimage:\n  repository: nginx\n  tag: "1.27"\n',
 'lab.yaml': 'replicas: 2\n'}

def call(*args, data=None, seconds=35):
    cp = subprocess.run(args,input=data,text=True,capture_output=True,timeout=seconds)
    if cp.returncode:
        raise RuntimeError((cp.stderr or cp.stdout or 'command failed').strip()[:350])
    return cp.stdout.strip()

def k(*args, data=None):
    return call('kubectl','--request-timeout=20s',*args,data=data)

def get(name,ns=None,optional=False):
    args = ['-n',ns] if ns else []
    args += ['get',name,'-o','json']
    if optional:
        args.append('--ignore-not-found')
    return json.loads(k(*args) or '{}')

def group(q):
    return (q-1)//5

def numbers(sel):
    if sel=='all':
        return list(range(1,21))
    if sel in ['q'+str(i) for i in range(1,21)]:
        return [int(sel[1:])]
    if sel in ['1','2','3','4']:
        return list(range(5*int(sel)-4,5*int(sel)+1))
    sys.exit('Use a set 1–4, q1–q20 or all.')

def save(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as f:
        f.write(text)

def question(i):
    n=group(i)
    return ('Q%d   |   Set %d   |   %s\nNamespace: %s\n\n%s\n\n%s\n\nVerify: verifyexam cka-mock q%d\n'
        %(i,n+1,TOPICS[n],NS[n],PROMPTS[i-1],[
            'Use Deployment Pod templates. Wait for cache to be scheduled before Q1. Do not change nodes.',
            'Keep the original web Deployment and clients. Verify the intended behavior in addition to the object.',
            'Keep both clients and isolate. The DNS exercise assumes the standard kube-dns labels and a policy-capable cluster.',
            'Work from ~/cka-mock/release. Use the starter chart there. Use a fresh lab for a new attempt.'
        ][n],i))

def helm(*args):
    return call('helm',*args,'-n',NS[3],seconds=75)

def set_up(g,only):
    ns=NS[g]
    def cmd(*args):
        return k('-n',ns,*args)
    def obj(kind,name,spec):
        payload={'apiVersion':'networking.k8s.io/v1','kind':kind,'metadata':{'name':name,'namespace':ns},'spec':spec}
        return k('create','-f','-',data=json.dumps(payload))
    def client(name,label):
        cmd('run',name,'--image=busybox:1.36','--labels=role='+label,'--restart=Never','--','sleep','10800')
    if g==0:
        cmd('run','cache','--image=nginx:1.27','--labels=role=cache')
        for name in ['index','near','front','batch']:
            cmd('create','deploy',name,'--image=nginx:1.27','--replicas='+('2' if name=='front' else '1'))
    elif g==1:
        cmd('create','deploy','web','--image=nginx:1.27')
        cmd('create','service','clusterip','front','--tcp=80:8081')
        cmd('create','cm','mode','--from-literal=MODE=dev')
        cmd('create','sa','audit')
        client('good','client')
        client('bad','other')
        if only==9:
            cmd('patch','svc','front','--type=merge','-p',json.dumps({'spec':{'selector':{'app':'web'},'ports':[{'port':80,'targetPort':80}]}}))
    elif g==2:
        cmd('create','deploy','echo','--image=nginx:1.27','--port=80')
        cmd('create','service','clusterip','entry','--tcp=80:8081')
        client('probe','probe')
        client('outsider','other')
        scope={'podSelector':{'matchLabels':{'role':'probe'}},'policyTypes':['Egress']}
        obj('NetworkPolicy','isolate',scope)
        if only in [12,13,14,15]:
            cmd('patch','svc','entry','--type=merge','-p',json.dumps({'spec':{'selector':{'app':'echo'},'ports':[{'port':80,'targetPort':8081 if only==12 else 80}]}}))
        if only==15:
            obj('NetworkPolicy','probe-out',dict(scope,egress=[{'to':[{'podSelector':{'matchLabels':{'app':'echo'}}}],'ports':[{'port':80,'protocol':'TCP'}]}]))
            obj('NetworkPolicy','echo-in',{'podSelector':{'matchLabels':{'app':'echo'}},'policyTypes':['Ingress'],'ingress':[{'from':[{'podSelector':scope['podSelector']}],'ports':[{'port':80,'protocol':'TCP'}]}]})
    else:
        for path,content in CHART.items():
            save(ROOT/'release'/path,content)
        path=ROOT/'release'
        if only in [17,18,19,20]:
            helm('install','beacon',str(path/'agent'),'-f',str(path/'lab.yaml'),'--set-string','image.tag=1.28')
        if only in [18,19]:
            helm('upgrade','beacon',str(path/'agent'),'--reuse-values','--set-string','image.tag=1.29')
        if only==19:
            save(path/'drill/base/app.yaml',helm('get','manifest','beacon','--revision','2')+'\n')
            save(path/'drill/base/kustomization.yaml','apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\nresources:\n  - app.yaml\n')

def start(sel,yes):
    qs=numbers(sel)
    gs=sorted(set(group(i) for i in qs))
    cluster=get('ns/kube-system')['metadata']['uid']
    context=k('config','current-context')
    if (ROOT/'attempt.json').is_file() and not ROOT.is_symlink():
        state=json.loads((ROOT/'attempt.json').read_text())
        if (state['cluster']==cluster and state['context']==context and set(qs)<=set(state['questions']) and
                all(get('ns/'+NS[g])['metadata']['uid']==state['namespaces'][NS[g]] for g in gs)):
            print('Resuming. No cluster resources or files have been changed.')
            for q in qs:
                print(question(q))
            return
    print('Context:',context,'  Create only:',', '.join(NS[i] for i in gs))
    if ROOT.exists() or ROOT.is_symlink():
        sys.exit('Existing ~/cka-mock left untouched. Reopen the saved questions or use a fresh playground.')
    for path in [HOME/('q%d.txt'%i) for i in qs]+[HOME/'cka-questions.txt']:
        if path.exists() or path.is_symlink():
            sys.exit('Refusing to overwrite '+str(path))
    for g in gs:
        if get('ns/'+NS[g],optional=True):
            sys.exit('Namespace already exists: '+NS[g]+'. Use a fresh playground.')
    if 3 in gs:
        call('helm','version','--short')
        if 19 in qs and get('ns/audit',optional=True):
            sys.exit('Namespace audit already exists. Use a fresh playground for q19.')
        for path in [TMP/f for n,f in [(19,'audit.yaml'),(20,'beacon-hpa.yaml')] if n in qs]:
            if path.exists() or path.is_symlink():
                sys.exit('Existing exam file: '+str(path)+'. Use a fresh playground.')
    if not yes and input('Disposable playground only. Type START to continue: ')!='START':
        sys.exit('Cancelled. No changes made.')
    if get('ns/kube-system')['metadata']['uid']!=cluster or k('config','current-context')!=context:
        sys.exit('Cluster or context changed. Aborting.')
    ROOT.mkdir(mode=0o700)
    state={'cluster':cluster,'context':context,'questions':qs,'namespaces':{},'services':{}}
    for g in gs:
        ns=NS[g]
        created=json.loads(k('create','ns',ns,'-o','json'))
        state['namespaces'][ns]=created['metadata']['uid']
        for attempt in range(30):
            if get('sa/default',ns,True):
                break
            time.sleep(1)
        else:
            raise RuntimeError('No default ServiceAccount in '+ns)
        set_up(g,qs[0] if len(qs)==1 else None)
        if g in (1,2):
            s=get('svc/'+('front' if g==1 else 'entry'),ns)
            state['services'][ns]=[s['metadata']['uid'],s['spec']['clusterIP']]
    for i in qs:
        save(HOME/('q%d.txt'%i),question(i))
    save(HOME/'cka-questions.txt','\n'.join(question(i) for i in qs))
    save(ROOT/'attempt.json',json.dumps(state,indent=2))
    print('Read ~/cka-questions.txt or ~/q%d.txt. Wait for initial Pods to become Ready.'%qs[0])
    if 3 in gs:
        print('For release tasks: cd ~/cka-mock/release')
    print('Grade with: verifyexam cka-mock '+sel)


def same_service(state,ns,svc):
    return (state['services'][ns]==[svc['metadata']['uid'],svc['spec']['clusterIP']]
            and svc['spec']['type']=='ClusterIP')

def ports(rule):
    return sorted((v.get('protocol','TCP'),v.get('port'),v.get('endPort')) for v in rule['ports'])

def ingress(ns,name,app,role):
    s=get('netpol/'+name,ns)['spec']
    return (s['podSelector']=={'matchLabels':{'app':app}} and s['policyTypes']==['Ingress']
            and len(s['ingress'])==1 and s['ingress'][0]['from']==[{'podSelector':{'matchLabels':{'role':role}}}]
            and ports(s['ingress'][0])==[('TCP',80,None)])

def document(source):
    # Client-only conversion avoids applying a candidate manifest.
    data=k('create','--validate=false','--dry-run=client','-f','-','-o','json',data=source)
    return json.loads(data)

def image_and_count(obj,tag,n):
    c=obj['spec']['template']['spec']['containers']
    return (obj['kind']=='Deployment' and obj['spec']['replicas']==n and
            any(x['name']=='app' and x['image']=='nginx:'+tag for x in c))

def check(i,state):
    ns=NS[group(i)]
    def resource(name):
        return get(name,ns)
    def template(name):
        return resource('deploy/'+name)['spec']['template']['spec']
    def app():
        return next(x for x in template('web')['containers'] if x['name']=='nginx')
    def matches(t,labels):
        return (t.get('topologyKey')==HOST and t.get('labelSelector')=={'matchLabels':labels}
                and t.get('namespaces',[ns])==[ns] and not any(z in t for z in ('namespaceSelector','matchLabelKeys','mismatchLabelKeys')))
    if i==1:
        node=resource('pod/cache')['spec']['nodeName']
        pod=template('index')
        return not pod.get('nodeName') and pod['nodeSelector'][HOST]==get('node/'+node)['metadata']['labels'][HOST]
    if i==2:
        pod=template('near')
        return (not pod.get('nodeName') and HOST not in pod.get('nodeSelector',{})
                and any(matches(v,{'role':'cache'}) for v in pod['affinity']['podAffinity']['requiredDuringSchedulingIgnoredDuringExecution']))
    if i==3:
        a=template('front')['affinity']['podAntiAffinity']
        return (not a.get('requiredDuringSchedulingIgnoredDuringExecution') and resource('deploy/front')['spec']['replicas']==2
                and any(v['weight']==100 and matches(v['podAffinityTerm'],{'app':'front'}) for v in a['preferredDuringSchedulingIgnoredDuringExecution']))
    if i==4:
        return any(t.get('key')=='dedicated' and t.get('operator','Equal')=='Equal' and t.get('value')=='batch' and t.get('effect')=='NoSchedule' for t in template('batch')['tolerations'])
    if i==5:
        return any(t['maxSkew']==1 and t['topologyKey']==HOST and t['whenUnsatisfiable']=='ScheduleAnyway' and t['labelSelector']=={'matchLabels':{'app':'front'}} for t in template('front')['topologySpreadConstraints'])
    if i in [6,11,12]:
        obj=resource('svc/'+('front' if i==6 else 'entry'))
        spec=obj['spec']
        selector=spec.get('selector')=={'app':'web' if i==6 else 'echo'}
        port=len(spec['ports'])==1 and any(p['port']==80 and p['protocol']=='TCP' and p['targetPort']==80 for p in spec['ports'])
        return same_service(state,ns,obj) and (selector if i==11 else port if i==12 else selector and port)
    if i==7:
        c=app()
        return (resource('cm/mode')['data']['MODE']=='prod' and not c.get('envFrom')
                and any(e['name']=='MODE' and e.get('valueFrom',{}).get('configMapKeyRef',{}).get('name')=='mode'
                        and e['valueFrom']['configMapKeyRef']['key']=='MODE' for e in c['env']))
    if i==8:
        rules=resource('role/observe')['rules']
        b=resource('rolebinding/audit-read')
        return (len(rules)==1 and rules[0]['apiGroups']==[''] and rules[0]['resources']==['pods']
                and sorted(rules[0]['verbs'])==['get','list'] and not rules[0].get('resourceNames')
                and b['roleRef']['kind']=='Role' and b['roleRef']['name']=='observe' and len(b['subjects'])==1
                and b['subjects'][0]['kind']=='ServiceAccount' and b['subjects'][0]['name']=='audit'
                and b['subjects'][0].get('namespace',ns)==ns)
    if i in (9,13):
        return ingress(ns,'web-in','web','client') if i==9 else ingress(ns,'echo-in','echo','probe')
    if i==10:
        r=app()['resources']
        return r['requests']['cpu']=='100m' and r['limits']['memory']=='128Mi'
    if i in (14,15):
        s=resource('netpol/probe-out')['spec']
        iso=resource('netpol/isolate')['spec']
        if (s['podSelector']!={'matchLabels':{'role':'probe'}} or s['policyTypes']!=['Egress']
                or iso['podSelector']!=s['podSelector'] or iso['policyTypes']!=['Egress'] or iso.get('egress')):
            return False
        app_peer={'podSelector':{'matchLabels':{'app':'echo'}}}
        dns_peer={'namespaceSelector':{'matchLabels':{'kubernetes.io/metadata.name':'kube-system'}},
                  'podSelector':{'matchLabels':{'k8s-app':'kube-dns'}}}
        web=any(r.get('to')==[app_peer] and ports(r)==[('TCP',80,None)] for r in s['egress'])
        dns=any(r.get('to')==[dns_peer] and ports(r)==[('TCP',53,None),('UDP',53,None)] for r in s['egress'])
        return (web and len(s['egress'])==1 and i==14) or (web and dns and len(s['egress'])==2)
    base=ROOT/'release/drill/base'
    if i==16:
        v=json.loads(helm('get','values','beacon','--revision','1','-o','json'))
        return (v['replicas']==2 and v['image']['tag']=='1.28' and
                image_and_count(document(helm('get','manifest','beacon','--revision','1')),'1.28',2))
    if i==17:
        revs=json.loads(helm('history','beacon','-o','json'))
        return int(revs[-1]['revision'])==2 and revs[-1]['status']=='deployed' and image_and_count(resource('deploy/beacon'),'1.29',2)
    if i==18:
        expected=document(helm('get','manifest','beacon','--revision','2'))
        return (document((base/'app.yaml').read_text())==expected and
                document(k('kustomize',str(base)))==expected and (base/'kustomization.yaml').is_file())
    if i==19:
        if get('ns/audit',optional=True):
            return False
        actual=document((TMP/'audit.yaml').read_text())
        return (actual==document(k('kustomize',str(base.parent/'audit'))) and
                actual['metadata']['name']=='audit-beacon' and actual['metadata']['namespace']=='audit'
                and image_and_count(actual,'1.29',3) and image_and_count(resource('deploy/beacon'),'1.29',2)
                and not get('deploy/audit-beacon','audit',True) and check(18,state))
    if i==20:
        raw=(TMP/'beacon-hpa.yaml').read_text()
        obj=document(raw)
        s=obj['spec']
        m=s['metrics']
        if not (obj['kind']=='HorizontalPodAutoscaler' and obj['apiVersion']=='autoscaling/v2' and
                obj['metadata']['name']=='beacon' and obj['metadata']['namespace']==ns and
                s['minReplicas']==2 and s['maxReplicas']==7 and s['scaleTargetRef']=={'apiVersion':'apps/v1','kind':'Deployment','name':'beacon'} and
                len(m)==1 and m[0]['type']=='Resource' and m[0]['resource']['name']=='cpu' and
                m[0]['resource']['target']=={'type':'Utilization','averageUtilization':65} and
                s['behavior']['scaleDown']['stabilizationWindowSeconds']==120):
            return False
        k('-n',ns,'apply','--dry-run=server','--validate=strict','-f','-',data=raw)
        return not get('hpa/beacon',ns,True)
    return False

def verify(sel):
    state=json.loads((ROOT/'attempt.json').read_text())
    qs=numbers(sel) if sel else state['questions']
    if not set(qs)<=set(state['questions']):
        sys.exit('Requested questions were not initialized. Use verifyexam cka-mock for this attempt.')
    if state['context']!=k('config','current-context') or get('ns/kube-system')['metadata']['uid']!=state['cluster']:
        sys.exit('Wrong cluster or context. Return to the original playground.')
    for n in set(group(i) for i in qs):
        ns=NS[n]
        if get('ns/'+ns)['metadata']['uid']!=state['namespaces'][ns]:
            sys.exit('The original namespace was replaced: '+ns)
    score=0
    for i in qs:
        reason=''
        try:
            ok=check(i,state)
        except (KeyError,TypeError,ValueError,IndexError,StopIteration,RuntimeError,OSError,subprocess.TimeoutExpired) as exc:
            ok=False
            reason='  '+str(exc).split('\n')[0][:110]
        print(('PASS' if ok else 'CHECK')+'  q%d   %s%s'%(i,PROMPTS[i-1].split('. ')[0],reason))
        score+=int(ok)
    print('%d/%d object and file checks. Verify actual scheduling, rollouts, DNS, policy behavior and application traffic separately.'%(score,len(qs)))
    return 0 if score==len(qs) else 1

def install():
    target=Path('/usr/local/bin') if os.geteuid()==0 else HOME/'.local/bin'
    target.mkdir(exist_ok=True,parents=True)
    files=[target/n for n in ('startexam','starexam','verifyexam')]
    if any(f.exists() or f.is_symlink() for f in files):
        sys.exit('Existing command found. No files changed. Use python3 mock-exam/exam.py start cka-mock 1 directly.')
    for path in files:
        with path.open('xb') as f:
            f.write(Path(__file__).read_bytes())
        path.chmod(0o755)
    print('Installed startexam, starexam and verifyexam in',target)
    if str(target) not in os.environ.get('PATH','').split(':'):
        print('Add that directory to PATH or use its absolute path.')

def main():
    args=sys.argv[1:]
    invoked=Path(sys.argv[0]).name
    if invoked in ('startexam','starexam','verifyexam'):
        args.insert(0,'verify' if invoked=='verifyexam' else 'start')
    if args==['install']:
        install()
        return 0
    parser=argparse.ArgumentParser(description='Disposable CKA playground practice')
    parser.add_argument('action',choices=['start','verify'])
    parser.add_argument('course',choices=['cka-mock'])
    parser.add_argument('selection',nargs='?',help='1 to 4, q1 to q20, or all')
    parser.add_argument('--yes',action='store_true',help='Confirm a disposable cluster without the START prompt')
    opt=parser.parse_args(args)
    if opt.action=='verify':
        return verify(opt.selection)
    start(opt.selection or '1',opt.yes)
    return 0

if __name__=='__main__':
    try:
        sys.exit(main())
    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired,EOFError) as exc:
        sys.exit('Stopped: '+str(exc)+'\nInspect the error. No automatic cleanup or resets. Use a fresh lab after incomplete setup.')

