"""Asynchronous Kubernetes operations for per-job Secrets."""

from __future__ import annotations

from typing import Any

from kubernetes_asyncio import client, config


class KubernetesSecretManager:
    """Create and attach temporary endpoint credential Secrets."""

    def __init__(self) -> None:
        self._api: client.CoreV1Api | None = None
        self._custom_api: client.CustomObjectsApi | None = None

    async def start(self) -> None:
        """Load in-cluster credentials, falling back to the local kubeconfig."""
        try:
            await config.load_incluster_config()
        except config.ConfigException:
            await config.load_kube_config()
        self._api = client.CoreV1Api()
        self._custom_api = client.CustomObjectsApi()

    async def close(self) -> None:
        """Close Kubernetes API clients."""
        if self._api is not None:
            await self._api.api_client.close()
        if self._custom_api is not None:
            await self._custom_api.api_client.close()

    @property
    def api(self) -> client.CoreV1Api:
        """Return the initialized Core API client."""
        if self._api is None:
            raise RuntimeError("KubernetesSecretManager has not been started")
        return self._api

    async def create_secret(self, namespace: str, name: str, api_key: str) -> None:
        """Create a per-job opaque Secret without logging its value."""
        body = client.V1Secret(
            metadata=client.V1ObjectMeta(
                name=name,
                namespace=namespace,
                labels={"app.kubernetes.io/managed-by": "aiperf-agent"},
            ),
            type="Opaque",
            string_data={"key": api_key},
        )
        await self.api.create_namespaced_secret(namespace=namespace, body=body)

    async def attach_owner_reference(
        self,
        namespace: str,
        secret_name: str,
        job_name: str,
        job_uid: str,
    ) -> None:
        """Attach the AIPerfJob as owner so Kubernetes garbage-collects the Secret."""
        body: dict[str, Any] = {
            "metadata": {
                "ownerReferences": [
                    {
                        "apiVersion": "aiperf.nvidia.com/v1alpha1",
                        "kind": "AIPerfJob",
                        "name": job_name,
                        "uid": job_uid,
                        "controller": True,
                        "blockOwnerDeletion": True,
                    }
                ]
            }
        }
        await self.api.patch_namespaced_secret(
            name=secret_name,
            namespace=namespace,
            body=body,
        )

    async def delete_secret(self, namespace: str, name: str) -> None:
        """Delete a temporary Secret, ignoring an already-removed object."""
        try:
            await self.api.delete_namespaced_secret(name=name, namespace=namespace)
        except client.ApiException as exc:
            if exc.status != 404:
                raise
