# SafeShip: bad releases roll themselves back

A GitOps pipeline around a small URL shortener. GitHub Actions does CI, Argo CD deploys,
and Argo Rollouts checks the error rate in Prometheus before completing a release.

```
git push -> GitHub Actions (test, build, scan, push image, update tag)
                                    |
                                    v
            Argo CD (in your cluster) pulls the change
                                    |
                                    v
            Argo Rollouts: 1 new pod of 5 -> check errors -> continue or abort
                                    ^
                                    |
                               Prometheus
```

## You need
Docker, [kind](https://kind.sigs.k8s.io/), kubectl, Git and a GitHub account.
About 8 GB of RAM is a comfortable amount.

## Run it
1. Create a **public** GitHub repo called `safeship` and push these files to `main`.
   Include the hidden `.github` folder.
2. In the repo's **Actions** tab, wait for `ci` to go green.
   If the last step is refused: Settings -> Actions -> General -> Workflow permissions
   -> Read and write, then run it again.
3. Make the image public: your profile -> Packages -> safeship -> Package settings
   -> Change visibility -> Public.
4. Run `git pull`, then `./setup.sh https://github.com/YOUR_USERNAME/safeship`
   (on Windows, use WSL).
5. `kubectl get pods -n safeship` should show 5 safeship pods, plus redis and loadgen.

Try the app:
```
kubectl port-forward -n safeship svc/safeship 8080:80
curl -X POST localhost:8080/api/shorten -H 'Content-Type: application/json' -d '{"url":"https://example.com"}'
```

## Demo: ship a bad release
Wait until the first version is healthy. Then, in `k8s/app/rollout.yaml`, change
`FAIL_RATE` from `"0"` to `"0.5"`, commit and push. Argo CD checks Git every few minutes
(click **Refresh** in its UI to skip the wait).

```
kubectl get rollout,analysisrun -n safeship
kubectl describe rollout safeship -n safeship
```
The analysis fails, the rollout is aborted (shows `Degraded`) and the old version keeps
serving all traffic. To finish, set `FAIL_RATE` back to `"0"` and push.

Argo CD UI: `kubectl port-forward -n argocd svc/argocd-server 8443:443`, open
https://localhost:8443, user `admin`, password from:
```
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d
```

## Delete everything
`kind delete cluster --name safeship`

## Limits (good interview topics)
- Traffic split is by pod count. Exact percentages need an ingress or service mesh.
- Redis has no persistent storage, so links are lost if it restarts.
- A first install has no earlier version to roll back to.
- Git still holds the bad setting after an abort, so you fix it with a new commit.
