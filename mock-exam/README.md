# CKA mock launcher

Four independent sets, 20 original tasks and a local grader for disposable Kubernetes playgrounds. The question files are plain text in the home directory of the account that starts the exercise. The launcher uses Python 3.8 or later and kubectl. Set 4 and the combined attempt also need Helm 3.19 or 4 with a working kubectl Kustomize command.

## Start on the control plane

Open a fresh [Killercoda CKA playground](https://killercoda.com/playgrounds/scenario/cka). Confirm that this is the disposable cluster you intend to change. Stay on the control-plane host and use the same account for setup and grading.

```bash
git clone --depth 1 -b cka-mock-runner https://github.com/HimanM/cka-2026-practice-labs-on-killercoda.git cka-lab
cd cka-lab
python3 mock-exam/exam.py install
startexam cka-mock 1
```

Type `START` when the displayed context and namespaces are correct. Installation writes only three new commands. Root installs to /usr/local/bin. Other users install to ~/.local/bin. If the latter is absent from your PATH, run `export PATH="$HOME/.local/bin:$PATH"`. The alternative spelling `starexam` also works. Without installation, use `python3 mock-exam/exam.py start cka-mock 1` and `python3 mock-exam/exam.py verify cka-mock 1` from the clone.

```bash
cat ~/cka-questions.txt
cat ~/q1.txt
kubectl -n place get pods -o wide
verifyexam cka-mock q1
verifyexam cka-mock 1
```

## Choose one starting mode per playground

| Starting command | Practice | Namespace | Time |
| --- | --- | --- | --- |
| `startexam cka-mock 1` | q1–q5 placement | place | 30 min |
| `startexam cka-mock 2` | q6–q10 repairs | repair | 30 min |
| `startexam cka-mock 3` | q11–q15 traffic | pathlab | 25 min |
| `startexam cka-mock 4` | q16–q20 releases | release-lab | 25 min |
| `startexam cka-mock q15` | Only the DNS policy question and its prerequisites | pathlab | 5 min |
| `startexam cka-mock all` | All 20 tasks | All four | 110 min plus review |

Each q number is global. For just the first question start a fresh session with `startexam cka-mock q1`. A whole set builds one shared scenario, so do its questions in order. Startup does not wait for containers to pull images. Inspect readiness before timing the attempt. Selecting an initialized question again displays its prompt without resetting the answer.

In set 2 the good and bad clients are prepared for you. For set 3 use the standard cluster DNS labels and a network plugin enforcing NetworkPolicy. Set 4 begins with `cd ~/cka-mock/release`. Use the local agent chart. Keep the two rendered files under /tmp on this same host.

## Grade

- `verifyexam cka-mock` grades everything initialized for the current attempt.
- `verifyexam cka-mock q1` checks an individual question.
- `verifyexam cka-mock 2` checks set 2 in an attempt that includes it.
- `verifyexam cka-mock all` checks the combined attempt.

One point per matching object or file. A failed or incomplete check returns exit code 1. Grading reads the original cluster and namespace identities. It compares Kubernetes fields, policies, release history and rendered artifacts. The HPA file goes through a server dry run. No answer gets applied by the verifier. Keep the requested names and exact selector shapes. The grader checks the requested policy objects and roles, not every possible alternative or other grant in the cluster.

## Prove runtime behavior separately

Check Pod placement and readiness, then test from the original clients. A policy can pass object validation even when the network plugin does not enforce it. Run these only in the appropriate sets.

```bash
kubectl -n place get pods -o wide
kubectl -n repair exec good -- wget -T 3 -O- http://front/
kubectl -n repair exec bad -- wget -T 3 -O- http://front/
kubectl -n repair auth can-i get secrets --as=system:serviceaccount:repair:audit
kubectl -n pathlab exec probe -- nslookup entry.pathlab
kubectl -n pathlab exec probe -- wget -T 3 -O- http://entry/
kubectl -n pathlab exec outsider -- wget -T 3 -O- http://entry/
kubectl -n release-lab get deploy,hpa
```

Expect the intended HTTP clients to succeed and the control clients to fail after the policies take effect. A failed baseline or a missing DNS service invalidates a negative test. Check Secret access is denied and the HPA remains uninstalled. The HTTP test Pods sleep for three hours. Check the playground session timer before starting a combined attempt.

## Reset and scope

Use a new disposable playground for a clean retry or a different starting mode. The launcher refuses existing target namespaces and question files and never deletes an existing lab. If setup fails midway, read the first error before starting afresh. There is no automatic teardown. The exercises make namespace-scoped changes plus namespace creation. They do not modify node labels, host manifests, cluster networking or etcd. Do not run them on a real cluster.

Object and file checks were tested with an isolated v1.37 API and a simulated node binding. Hosted Killercoda behavior requires a live worker, image access and compatible networking. These are independent training tasks.

