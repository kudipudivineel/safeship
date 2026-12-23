#!/usr/bin/env bash
# Usage: ./setup.sh https://github.com/YOUR_USERNAME/safeship
set -euo pipefail
cd "$(dirname "$0")"

REPO_URL="${1:?Give your GitHub repo URL, e.g. ./setup.sh https://github.com/you/safeship}"

for tool in docker kind kubectl; do
  command -v "$tool" >/dev/null || { echo "Please install $tool first"; exit 1; }
done

kind get clusters | grep -qx safeship || kind create cluster --name safeship
kubectl config use-context kind-safeship

kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argocd --server-side --force-conflicts \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.7/manifests/install.yaml

kubectl create namespace argo-rollouts --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argo-rollouts --server-side --force-conflicts \
  -f https://github.com/argoproj/argo-rollouts/releases/download/v1.11.0/install.yaml

kubectl apply -f k8s/platform/prometheus.yaml

kubectl wait -n argocd --for=condition=Available deployment --all --timeout=600s
kubectl wait -n argo-rollouts --for=condition=Available deployment --all --timeout=600s

sed "s|REPO_URL|${REPO_URL}|" argocd/application.yaml | kubectl apply -f -

echo "Done. Watch with: kubectl get pods -n safeship -w"
