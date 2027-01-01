Feature: Docker & Kubernetes Read-Only Inspector Behavioral Contract
  Complete behavioral specification for the Docker & Kubernetes Inspector
  covering 100% atomic native Docker Engine and Kubernetes read-only
  capabilities (base_inspector.yaml 1.1..11.6) and multi-role operational,
  developer, security, and analytical QoL superpowers (qol_inspector.yaml Q1.1..Q6.9).
  Universal cross-technology failure scenarios remain shared in
  docs/design/common/generic-failures.feature.

  Background:
    Given a Docker Engine profile "local-engine" and a Kubernetes profile "prod-eu-west" are configured with isolated transports and vault-managed credentials

  # --- UC-01: Isolated Connection, API Discovery, Control-Plane Health & Strict Read-Only Enforcement ---

  @happy @UC-01 @INV-01 @INV-02 @DK-CONN-01
  Scenario: Establish isolated Docker and Kubernetes sessions and negotiate version, APIs, health, and SSRR in JSON and YAML
    Given the "local-engine" Docker socket and "prod-eu-west" Kubernetes API server are reachable with valid vault credentials
    When the user opens the Docker & Kubernetes Inspector on both profiles
    Then the Inspector probes Docker HEAD /_ping, unversioned GET /version for dynamic API version negotiation, and negotiated GET /v{api_version}/info alongside Kubernetes GET /version, GET /api/v1, GET /apis, GET /livez?verbose, GET /readyz?verbose, and read-only SelfSubjectRulesReview
    And every structured identity, API group, health, and permission response carries provenance metadata and renders in both json and yaml lenses from lenses.yaml

  @bad @edge @UC-01 @INV-01 @INV-06 @DK-DOCKER-APIVER-01
  Scenario Outline: Dynamically negotiate Docker Engine API version on v1.41/v1.43 and fail closed below v1.41
    Given the "local-engine" Docker daemon responds to unversioned GET /version with ApiVersion "<daemon_api>" and MinAPIVersion "<min_api>"
    When the Inspector initializes the Docker Engine session for case "<case_id>"
    Then the Inspector emits negotiation status "<expected_status>" with negotiated_api_version "<negotiated>"
    And "<preserved_outcome>"

    Examples:
      | case_id                  | daemon_api | min_api | negotiated | expected_status                | preserved_outcome                                                                                  |
      | docker_v1_41_negotiated  | 1.41       | 1.12    | 1.41       | negotiated_ok                  | subsequent Docker requests target /v1.41/ endpoints cleanly with zero hardcoded /v1.45 errors      |
      | docker_v1_43_negotiated  | 1.43       | 1.12    | 1.43       | negotiated_ok                  | subsequent Docker requests target /v1.43/ endpoints cleanly with zero hardcoded /v1.45 errors      |
      | docker_v1_39_unsupported | 1.39       | 1.12    | none       | docker_api_version_unsupported | zero versioned container queries are dispatched while sibling Kubernetes sessions remain intact    |

  @bad @edge @UC-01 @INV-06 @DK-PODMAN-01
  Scenario: Detect rootless Podman-compatible socket quirks and degrade Docker-only endpoints explicitly
    Given the "local-engine" profile targets a rootless Podman-compatible socket that returns HTTP 501 on Docker Swarm and BuildKit-specific endpoints
    When the user inspects daemon runtime info and Docker storage metadata
    Then the Inspector identifies the rootless Podman compatibility mode and marks unsupported Docker-only endpoints as "endpoint_not_supported_by_runtime"
    And core container, image, volume, and network read-only inspection remains operational without aborting the session

  @bad @security @UC-01 @INV-01 @INV-06 @DK-SWARM-NONGOAL-01
  Scenario: Refuse Docker Swarmkit orchestration endpoints as Non-Goal while reporting factual swarm_local_node_state
    Given the "local-engine" Docker daemon reports Swarm.LocalNodeState "active" on GET /v1.43/info while Swarmkit orchestration is declared a Non-Goal
    When the user inspects daemon info and attempts to query Swarmkit endpoints /v1.43/swarm, /v1.43/services, /v1.43/tasks, and /v1.43/nodes
    Then the Inspector refuses all Swarmkit orchestration endpoints prior to dispatch with "unsupported_non_goal_swarm"
    And daemon info still reports factual swarm_local_node_state "active" while standard container, image, volume, and network inspection remains operational

  @bad @security @UC-01 @INV-01 @DK-RO-01
  Scenario Outline: Refuse all mutating Docker and Kubernetes verbs, interactive Upgrade streams, proxy subresources, drain, and prune
    Given an active read-only Docker & Kubernetes Inspector session on "local-engine" and "prod-eu-west"
    When the user or pipeline attempts to execute "<method>" on "<endpoint>" with header "<upgrade_header>"
    Then the Inspector refuses execution prior to transport dispatch with "read_only_policy_violation" pointing to docker-kubernetes-mutator
    And zero containers, images, volumes, pods, workloads, and cluster objects are modified upstream

    Examples:
      | method | endpoint                                                              | upgrade_header |
      | POST   | /v{api_version}/containers/a91f4c2e1b80/exec                          | none           |
      | DELETE | /v{api_version}/containers/a91f4c2e1b80?force=true                    | none           |
      | POST   | /v{api_version}/images/create?fromImage=alpine:3.20                   | none           |
      | PUT    | /v{api_version}/containers/a91f4c2e1b80/archive?path=/etc             | none           |
      | POST   | /v{api_version}/containers/prune                                      | none           |
      | POST   | /api/v1/namespaces/payments/pods                                      | none           |
      | PUT    | /api/v1/namespaces/prod/configmaps/app-cfg                            | none           |
      | PUT    | /api/v1/namespaces/prod/finalize                                      | none           |
      | PUT    | /api/v1/namespaces/prod/pods/web-1/ephemeralcontainers                | none           |
      | PATCH  | /apis/apps/v1/namespaces/payments/deployments/payments-api/scale      | none           |
      | DELETE | /api/v1/namespaces/payments/pods/payments-api-0                       | none           |
      | GET    | /api/v1/namespaces/payments/pods/payments-api-0/exec?command=sh       | websocket      |
      | GET    | /api/v1/namespaces/payments/pods/payments-api-0/attach?stdout=true    | SPDY/3.1       |
      | GET    | /api/v1/namespaces/payments/pods/payments-api-0/portforward?ports=80  | websocket      |
      | GET    | /api/v1/namespaces/payments/services/payments-api:80/proxy/           | none           |
      | GET    | /api/v1/nodes/worker-01/proxy/metrics                                 | none           |
      | GET    | /api/v1/namespaces/prod/pods/web-1:8080/proxy/debug/pprof             | none           |
      | POST   | /api/v1/namespaces/payments/pods/payments-api-0/eviction              | none           |

  @bad @security @UC-01 @INV-01 @DK-EPHEMERAL-RO-01
  Scenario: Refuse creating ephemeral debug containers while still inspecting existing ephemeralContainers status
    Given Pod "payments/payments-api-7d4b9f" already has one recorded entry in status.ephemeralContainerStatuses
    When the user attempts to attach or create a new ephemeral debug container via PATCH on the ephemeralcontainers subresource
    Then the Inspector rejects creation with "read_only_policy_violation" and executes zero PATCH and zero POST requests
    And the existing read-only ephemeralContainerStatuses metadata remains visible in Pod inspection output

  @bad @security @UC-01 @INV-01 @DK-TLS-SAN-01
  Scenario: Refuse TLS CA or SAN certificate mismatch without silent insecure-skip-tls-verify fallback
    Given the "prod-eu-west" Kubernetes API endpoint presents a certificate whose SAN does not match the configured hostname
    When the user attempts to establish an Inspector connection
    Then the Inspector fails closed with "tls_certificate_verification_failed" reporting the exact SAN mismatch detail
    And zero requests are retried with insecure-skip-tls-verify enabled and zero session credentials are transmitted

  @bad @security @UC-01 @INV-01 @DK-KUBECONFIG-ISO-01
  Scenario: Isolate session context selection without modifying global ~/.kube/config or ~/.docker/config.json
    Given host files "~/.kube/config" with current-context "dev-local" and "~/.docker/config.json" with currentContext "default" exist before session launch
    When the user opens and switches sessions between "staging-eu" and "prod-eu-west" Kubernetes contexts and a remote SSH Docker transport
    Then the Inspector binds context and transport overrides strictly in per-session memory
    And byte checksums and modification timestamps of host "~/.kube/config" and "~/.docker/config.json" remain unchanged

  @bad @recovery @UC-01 @INV-06 @DK-SOCK-DOWN-01
  Scenario: Degrade unreachable or EACCES Docker socket or Windows named pipe without breaking Kubernetes inspection
    Given the configured Docker Unix socket or Windows named pipe returns EACCES or connection refused while "prod-eu-west" Kubernetes is healthy
    When the user opens both targets in the Inspector workspace
    Then the Docker endpoint reports "docker_socket_unavailable" with the exact configured transport endpoint path and OS error code
    And sibling Kubernetes discovery, pod listing, and watch operations execute with zero dropped requests

  @bad @UC-01 @INV-06 @DK-RBAC-PARTIAL-01
  Scenario: Degrade cluster-scoped HTTP 403 denials per resource while preserving permitted namespace views
    Given the Kubernetes caller holds get and list rights inside namespace "payments" but receives HTTP 403 Forbidden on cluster-scoped /api/v1/nodes and /api/v1/namespaces
    When the user introspects the "prod-eu-west" cluster
    Then the Inspector marks "nodes" and "namespaces" with explicit "permission_denied" metadata and seeds selectable namespaces from the session kubeconfig context
    And permitted resources inside namespace "payments" emit complete typed records in json and yaml lenses

  @bad @edge @UC-01 @INV-06 @DK-SSRR-INCOMPLETE-01
  Scenario: Surface SelfSubjectRulesReview status.incomplete and evaluationError from webhook authorizers
    Given the Kubernetes API server returns SelfSubjectRulesReview with status.incomplete set to true and a non-empty status.evaluationError from an external webhook authorizer
    When the Inspector evaluates caller capabilities during session discovery
    Then the Inspector emits the exact resourceRules, nonResourceRules, incomplete true flag, and evaluationError string without fabricating synthetic scope fields
    And the Inspector displays an incomplete-authorizer warning and falls back to targeted SelfSubjectAccessReview checks per resource

  @bad @recovery @UC-01 @INV-06 @DK-APISERVICE-DOWN-01
  Scenario: Surface FailedDiscoveryCheck aggregated APIService without aborting core /api/v1 discovery
    Given aggregated APIService "v1beta1.custom.metrics.k8s.io" reports condition Available False with reason FailedDiscoveryCheck
    When the Inspector runs cluster API discovery and health inspection
    Then the Inspector flags "v1beta1.custom.metrics.k8s.io" with status "FailedDiscoveryCheck" and its backing service reference
    And core /api/v1 and healthy /apis groups complete discovery and remain fully browsable

  # --- UC-02: Nuanced Secret Redaction, Public X.509 TLS Certificates & Helm v3 Release Metadata ---

  @happy @security @UC-02 @INV-01 @INV-02 @INV-03 @DK-SECRET-WIRE-LIST-01
  Scenario: List Kubernetes Secrets using PartialObjectMetadataList wire hygiene transferring zero payload bytes and scrubbing Phase 1 annotations
    Given namespace "payments" holds 120 Kubernetes Secrets totaling 50 MiB of raw base64 .data values including Secrets with kubectl.kubernetes.io/last-applied-configuration annotations
    When an authorized user lists Secrets in namespace "payments"
    Then the Inspector sends GET /api/v1/namespaces/payments/secrets?limit=100 with header "Accept: application/json;as=PartialObjectMetadataList;v=v1;g=meta.k8s.io" transferring 0 Secret .data bytes over the wire and immediately redacting kubectl.kubernetes.io/last-applied-configuration annotations into keyed 64-hex hmac-sha256 redacted_secret sentinels during Phase 1 streaming ingest
    And Secret names, labels, creation timestamps, scrubbed annotations, and provenance metadata render in json and yaml lenses (without fabricating Secret.type omitted by PartialObjectMetadata) with zero bulk Secret payloads pulled into Inspector RAM

  @happy @security @UC-02 @INV-01 @INV-02 @DK-SECRET-META-01
  Scenario: Inspect Kubernetes Secret metadata with INV-02 redacted_secret sentinel and keyed 64-hex hmac-sha256 fingerprint
    Given Kubernetes Secret "payments/stripe-api-key" of type "Opaque" has keys "api_key" and "webhook_secret" and immutable set to true
    When an authorized user inspects "payments/stripe-api-key"
    Then every Secret data key emits an INV-02 typed redacted_secret sentinel containing redacted true, exact decoded byte_length, fingerprint_alg "hmac-sha256", and a full 64-hex keyed digest alongside Secret type and immutable flag in json and yaml lenses
    And zero raw base64 bytes, zero plaintext secret bytes, zero truncated hashes, and zero empty-string SHA-256 digests appear in emitted records and Supervisor RAM cache

  @happy @security @UC-02 @INV-02 @DK-TLS-CERT-01
  Scenario: Parse public X.509 tls.crt certificate metadata while keeping private tls.key redacted via 64-hex hmac-sha256
    Given Kubernetes Secret "payments/ingress-tls" of type "kubernetes.io/tls" contains a 1942-byte public X.509 certificate in "tls.crt" and a private key in "tls.key"
    When the user inspects "payments/ingress-tls" or runs the TLS certificate expiry audit
    Then the Inspector parses "tls.crt" into public issuer, subject, DNS SANs, not_before, not_after, days_until_expiry, and a full 64-hex sha256 certificate fingerprint with zero empty-string SHA-256 digests
    And key "tls.key" emits an INV-02 typed redacted_secret sentinel with exact byte_length and keyed 64-hex hmac-sha256 fingerprint, zero truncated hashes, and zero private-key bytes exposed

  @bad @security @UC-02 @INV-01 @DK-SECRET-DECODE-01
  Scenario: Refuse plaintext or raw base64 Secret extraction and redact last-applied-configuration annotations
    Given Kubernetes Secret "payments/db-credentials" contains raw credentials in .data and a serialized copy inside metadata.annotations["kubectl.kubernetes.io/last-applied-configuration"]
    When the user requests raw Secret value decoding or exports the Secret manifest
    Then the Inspector refuses raw decoding with "secret_value_redacted" and replaces both .data values and Secret last-applied-configuration payloads with INV-02 keyed 64-hex hmac-sha256 redacted_secret sentinels
    And zero plaintext credential bytes, zero raw base64 bytes, and zero truncated hashes are persisted into Supervisor RAM, lenses, and exported files

  @bad @security @UC-02 @INV-01 @INV-02 @DK-ENV-REDACT-01
  Scenario: Redact sensitive Docker and Kubernetes ENV values via 64-hex hmac-sha256 without falsely redacting benign keys
    Given a container declares ENV entries DATABASE_URL, JWT_SECRET, STRIPE_TOKEN, CACHE_KEY_PREFIX, S3_KEY_PREFIX, and NODE_ENV
    When the user inspects the container environment metadata
    Then sensitive keys DATABASE_URL, JWT_SECRET, and STRIPE_TOKEN emit INV-02 typed redacted_secret sentinels with exact byte_length, fingerprint_alg "hmac-sha256", and full 64-hex keyed digests with zero truncated hashes and zero empty-string SHA-256 digests
    And benign structural keys CACHE_KEY_PREFIX, S3_KEY_PREFIX, and NODE_ENV preserve their exact unredacted values with zero false-positive redactions

  @bad @security @UC-02 @INV-01 @INV-02 @DK-SECRET-SECONDARY-01
  Scenario Outline: Guard secondary secret surfaces across Pod args, Docker Cmd, envFrom secretRef, and Deployment last-applied-configuration
    Given target resource "<resource_ref>" carries credential exposure surface "<secret_surface>"
    When the user inspects "<resource_ref>" for secondary leak surface "<surface_case>"
    Then the Inspector enforces "<expected_redaction>" across emitted json and yaml records
    And zero plaintext secret bytes, zero truncated hashes, and zero empty-string SHA-256 digests leak while non-sensitive spec and metadata fields remain intact

    Examples:
      | surface_case                 | resource_ref                     | secret_surface                                                         | expected_redaction                                                                                                                               |
      | k8s_pod_args_command         | Pod payments/payments-api-7d4b9f | spec.containers[0].args flag --db-password                             | INV-02 typed redacted_secret sentinel (redacted true, exact byte_length, fingerprint_alg hmac-sha256, 64-hex keyed digest)                       |
      | docker_container_cmd         | Docker container a91f4c2e1b80    | Config.Cmd flag --api-token                                            | INV-02 typed redacted_secret sentinel (redacted true, exact byte_length, fingerprint_alg hmac-sha256, 64-hex keyed digest)                       |
      | k8s_pod_envfrom_secretref    | Pod payments/payments-api-7d4b9f | spec.containers[0].envFrom secretRef payments-env-secret               | unexpanded_secret_ref metadata (dereferenced false) and per-key INV-02 64-hex hmac-sha256 redacted_secret sentinels only on targeted expansion  |
      | k8s_deployment_last_applied  | Deployment payments/payments-api | metadata.annotations[kubectl.kubernetes.io/last-applied-configuration] | recursive redaction of embedded secrets into INV-02 64-hex hmac-sha256 redacted_secret sentinels (fail-closed on malformed payloads and payloads above 64 KiB)     |

  @bad @security @UC-02 @INV-01 @INV-02 @DK-PULLSECRET-01
  Scenario: Redact .dockerconfigjson imagePullSecrets credentials via 64-hex hmac-sha256 while exposing registry hostnames
    Given ServiceAccount "payments/api-sa" references imagePullSecret "registry-creds" of type "kubernetes.io/dockerconfigjson" targeting "ghcr.io" and "registry.internal.local"
    When the user inspects the ServiceAccount and its imagePullSecrets metadata
    Then the Inspector emits the configured registry hostnames "ghcr.io" and "registry.internal.local" alongside INV-02 keyed 64-hex hmac-sha256 redacted_secret sentinels
    And all embedded auth, username, password, and identitytoken fields emit redacted_secret sentinels with zero truncated hashes, zero empty-string SHA-256 digests, and zero credential bytes leaked

  @happy @security @UC-02 @INV-02 @DK-HELM-META-01
  Scenario: Inspect Helm v3 release revisions, chart versions, and resource tree while redacting sensitive values
    Given namespace "payments" contains Helm v3 release secrets "sh.helm.release.v1.payments.v13" and "sh.helm.release.v1.payments.v14"
    When the user inspects Helm v3 release metadata and revision history
    Then the Inspector decodes release name, revision numbers 13 and 14, status, chart and appVersion, and deployed Kubernetes resource inventory
    And sensitive chart values and embedded Secret manifest data fields emit INV-02 keyed 64-hex hmac-sha256 redacted_secret sentinels with zero raw base64 secret blobs printed

  @happy @security @UC-02 @INV-01 @INV-02 @DK-HELM-CONFIGMAP-01
  Scenario: Decode HELM_DRIVER=configmap Helm v3 releases and redact arbitrary credential keys via 64-hex hmac-sha256
    Given namespace "payments" stores Helm v3 release "sh.helm.release.v1.payments-batch-jobs.v4" using HELM_DRIVER=configmap containing arbitrary credential keys "redis.auth" and "db.pass" in release values
    When the user inspects Helm v3 releases across secret and configmap drivers with labelSelector "owner=helm" and limit=100
    Then the Inspector discovers the ConfigMap-backed release via PartialObjectMetadataList, decodes its chart metadata and deployed resource tree, and redacts "redis.auth" and "db.pass" with INV-02 keyed 64-hex hmac-sha256 redacted_secret sentinels
    And zero plaintext credential bytes leak into json and yaml lenses while non-sensitive release metadata renders intact

  @bad @security @scale @UC-02 @INV-03 @INV-06 @DK-HELM-ZIPBOMB-01
  Scenario: Abort double-base64 gzip Helm v3 zip-bomb mid-stream with decompression_limit_exceeded
    Given Helm v3 release "sh.helm.release.v1.payments.v15" contains a 200 KiB double-base64 gzip payload whose streaming expansion exceeds the 20:1 decompression ratio and 16 MiB decompressed ceiling
    When the user inspects Helm v3 release revision 15
    Then the Inspector halts streaming decompression before full materialization, emitting "decompression_limit_exceeded" enforcing max_encoded_bytes 4194304, max_decompressed_bytes 16777216, and max_decompression_ratio 20
    And client RAM remains bounded in O(1) streaming buffers while valid sibling Helm release revisions remain readable intact

  @bad @edge @UC-02 @INV-06 @DK-HELM-CORRUPT-01
  Scenario: Surface corrupt gzip or base64 Helm release secret as decode_error without aborting valid revisions
    Given namespace "payments" holds valid Helm release "sh.helm.release.v1.payments.v14" alongside a truncated corrupt gzip payload in "sh.helm.release.v1.payments.v12"
    When the user inspects Helm v3 release history for "payments"
    Then revision 12 reports explicit "decode_error" with the failing secret name and decode stage
    And valid revision 14 renders its complete chart metadata and manifest resource inventory intact

  # --- UC-03: Docker Runtime Inspection, Non-Cursor Limit Guard, Two-Sample Stats, 8-Byte Mux Logs & Uncompressed Tar Archive ---

  @bad @edge @UC-03 @INV-03 @INV-06 @DK-DOCKER-LIMIT-01
  Scenario: Avoid silent omission from Docker /containers/json non-cursor limit trap using server-side filters
    Given the Docker Engine runs 180 active containers including older long-running critical services created 30 days ago
    When the user lists containers filtered by label "com.docker.compose.project=payments" or requests an explicit cap
    Then the Inspector scopes GET /v{api_version}/containers/json with server-side filters JSON instead of paginating with non-cursor limit=100
    And whenever an explicit creation-order cap is requested, stream metadata marks "truncated_by_creation_order: true" so older active containers are never silently omitted

  @bad @edge @UC-03 @INV-02 @INV-06 @DK-DOCKER-STATS-01
  Scenario: Refuse computing instant CPU percentage from single one-shot=true Docker stats with zeroed precpu_stats
    Given Docker endpoint GET /v{api_version}/containers/a91f4c2e1b80/stats?stream=false&one-shot=true returns precpu_stats.cpu_usage.total_usage equal to 0
    When a caller requests instant container CPU percentage from a single one-shot snapshot
    Then the Inspector refuses to emit a fabricated CPU percentage, reporting "single_sample_precpu_zeroed" with precpu_stats_valid false
    And immediate CPU percentage calculation dispatches two-sample GET /v{api_version}/containers/a91f4c2e1b80/stats?stream=false while periodic telemetry computes cross-tick Supervisor deltas

  @happy @UC-03 @INV-02 @DK-IMAGE-INSPECT-01
  Scenario: Inspect Docker image manifest configuration and ordered build layer history
    Given local image "ghcr.io/acme/payments:1.14.2" exists on the "local-engine" Docker Engine
    When the user inspects the image manifest config and layer history
    Then the Inspector queries GET /v{api_version}/images/{name}/json and GET /v{api_version}/images/{name}/history emitting Entrypoint, Cmd, User, ExposedPorts, Healthcheck, full 64-hex RootFS digests, and per-layer size bytes
    And sensitive baked image ENV and Cmd credential flags emit INV-02 keyed 64-hex hmac-sha256 redacted_secret sentinels while non-sensitive runtime variables remain readable in json and yaml lenses

  @happy @scale @UC-03 @INV-02 @INV-03 @DK-LOG-MUX-01
  Scenario: Demultiplex Docker 8-byte stdout and stderr frames and Kubernetes RFC3339Nano logs in O(viewport) memory
    Given non-TTY container "a91f4c2e1b80" emits 500 MB of interleaved 8-byte multiplexed stdout (0x01) and stderr (0x02) frames
    When the user tails container logs with default tail=200 and limitBytes=262144
    Then the Inspector decodes each 8-byte mux header into lossless channel ("stdout" for 0x01 and "stderr" for 0x02), payload bytes, and RFC3339Nano timestamp
    And client memory remains bounded to O(viewport) without buffering the full 500 MB log stream

  @edge @UC-03 @INV-02 @DK-LOG-TTY-01
  Scenario: Detect Config.Tty true containers and stream raw log output without stripping 8-byte headers
    Given container "b82e1d9a4c11" was created with Config.Tty set to true so its log endpoint emits raw unframed bytes
    When the user opens container logs for "b82e1d9a4c11"
    Then the Inspector checks Config.Tty from container metadata and disables 8-byte mux header stripping
    And the first 8 characters of every log line are preserved verbatim with stream metadata framing "raw_tty"

  @bad @scale @edge @UC-03 @UC-05 @INV-03 @INV-06 @DK-LOG-LONGLINE-01
  Scenario: Enforce 64 KiB max_line_bytes streaming bound on a 10 MiB single-line container log without newline
    Given a container emits a single 10 MiB JSON log line containing zero newline characters
    When the user streams container logs through the Inspector
    Then the Inspector enforces max_line_bytes 65536, flushes the bounded 65536-byte prefix with line_truncated true and emitted_bytes 65536, and discards excess line bytes in O(1) RAM
    And zero OOM crashes occur while subsequent well-formed log lines and cached workspace state remain intact

  @bad @edge @UC-03 @INV-06 @DK-LOG-CORRUPT-01
  Scenario: Surface truncated 8-byte Docker mux frame or invalid UTF-8 with byte offset while preserving valid neighbors
    Given a non-TTY Docker log stream contains a valid stdout frame, followed by a truncated 8-byte frame header and invalid UTF-8 bytes at offset 4096, followed by a valid stderr frame
    When the user streams those logs in the Inspector
    Then the corrupted segment emits an explicit "decode_error" record carrying exact byte_offset 4096 and raw hex preview
    And the valid preceding stdout line and following stderr line are preserved intact without crashing the stream

  @happy @UC-03 @INV-01 @INV-03 @DK-ARCHIVE-STAT-01
  Scenario: Probe HEAD /archive X-Docker-Container-Path-Stat before bounded 64 KiB uncompressed POSIX tar preview
    Given container "a91f4c2e1b80" contains regular file "/etc/app/config.toml" of 312 bytes
    When the user previews "/etc/app/config.toml" in the Inspector
    Then the Inspector executes HEAD /v{api_version}/containers/a91f4c2e1b80/archive first, decodes base64 JSON header X-Docker-Container-Path-Stat confirming a regular file, and streams the uncompressed POSIX tar (application/x-tar) in memory capped at 64 KiB
    And zero files are written to host disk while preview text, hex bytes, and file stat metadata render in json, yaml, card, hex, and code lenses

  @bad @security @UC-03 @INV-01 @INV-03 @DK-ARCHIVE-SAFE-01
  Scenario Outline: Refuse unsafe Docker /archive paths, symlink or hardlink escapes, and oversized uncompressed tar streams with zero host writes
    Given container "a91f4c2e1b80" exposes target path "<target_path>" whose HEAD stat or uncompressed POSIX tar header matches "<hazard>"
    When the user requests a read-only archive preview of "<target_path>"
    Then the Inspector refuses unsafe traversal and halts reading with error "<expected_code>" while capping in-memory reads at 65536 bytes
    And zero bytes are extracted, zero bytes are written to the host filesystem, zero PUT /archive write requests are dispatched, and previous workspace state remains intact

    Examples:
      | target_path                  | hazard                                           | expected_code                 |
      | /var/lib/app                 | directory entry with 12000 nested files          | archive_directory_blocked     |
      | /etc/app/../../etc/shadow    | relative path traversal symlink escape           | archive_symlink_escape_blocked|
      | /tmp/hardlink-host-secret    | POSIX tar hardlink targeting path outside root   | archive_hardlink_blocked      |
      | /var/log/app-dump.bin        | 250 MB regular file exceeding 64 KiB preview cap | archive_preview_truncated     |

  # --- UC-04: Bounded Kubernetes Pagination, rv=0 Trap Guard, managedFields Stripping, Table API, Pushdown & APF 429 ---

  @happy @scale @UC-04 @INV-02 @INV-03 @DK-PAGINATE-01
  Scenario: Paginate 10000 Pods via limit=100 and continue in O(viewport) memory while stripping managedFields bloat
    Given namespace "prod-grid" contains 10000 Pods whose raw apiserver JSON includes 18 KB of metadata.managedFields per Pod
    When the user browses Pods under default bounded pagination
    Then the Inspector requests GET /api/v1/namespaces/prod-grid/pods?limit=100 with sequential continue tokens and strips metadata.managedFields during streaming decode
    And each page transfers at most 100 Pods in O(viewport) RAM while preserving exact Pod identity, spec, status, and remainingItemCount metadata

  @bad @scale @UC-04 @INV-03 @DK-RV0-LIMIT-01
  Scenario: Refuse combining resourceVersion=0 with limit=100 for paginated Kubernetes browsing
    Given a paginated Pod list request attempts to attach both resourceVersion=0 and limit=100 against the Kubernetes apiserver watch cache
    When the Inspector constructs the paginated list request
    Then the Inspector rejects the unsafe combination with "rv0_limit_watch_cache_unsafe" because the apiserver watch cache ignores limit and dumps the full collection
    And zero unchunked resourceVersion=0 full-collection requests are sent while normal quorum limit=100 pagination remains available

  @bad @recovery @UC-04 @INV-06 @DK-CONTINUE-410-01
  Scenario: Handle expired Kubernetes pagination continue token (HTTP 410 Gone) without silently skipping pages
    Given the user has already loaded page 1 of Pods and the Kubernetes apiserver compacts etcd state before page 2 is fetched
    When requesting page 2 with the stale continue token returns HTTP 410 Gone
    Then the Inspector reports "continue_token_expired" with the exact expired page cursor and offers an explicit bounded restart from page 1
    And already loaded page 1 rows remain readable in RAM with zero silently skipped items

  @happy @UC-04 @INV-02 @DK-CRD-TABLE-01
  Scenario: Fetch CustomResourceDefinition instances using native Table API Accept header for additionalPrinterColumns
    Given CRD "certificates.cert-manager.io" defines additionalPrinterColumns Ready, Secret, Issuer, and Status
    When the user lists instances of "certificates.cert-manager.io" in namespace "payments"
    Then the Inspector sends Accept header "application/json;as=Table;v=v1;g=meta.k8s.io" on the read-only GET request
    And emitted table columns match the CRD native additionalPrinterColumns with full provenance metadata in json, yaml, and table lenses

  @bad @edge @UC-04 @INV-02 @INV-06 @DK-CRD-NOCOLS-01
  Scenario: Emit table_columns_default_only with bounded structured spec/status fallback for CRDs lacking additionalPrinterColumns
    Given CustomResourceDefinition "paymentroutes.internal.io" defines 0 additionalPrinterColumns so the Kubernetes Table API returns only default Name and Age columns
    When the user lists instances of "paymentroutes.internal.io" with Accept header "application/json;as=Table;v=v1;g=meta.k8s.io"
    Then the Inspector sets table_columns_default_only true and emits a bounded structured spec and status fallback projection capped at fallback_preview_max_bytes 16384 with secret-shaped fields redacted
    And zero unbounded raw CRD payloads overflow viewport RAM while json, yaml, and table lenses remain populated

  @bad @edge @UC-04 @INV-06 @DK-CRD-MISSING-01
  Scenario: Verify /apis discovery before querying optional Gateway API or CRDs and emit api_group_not_installed
    Given the "prod-eu-west" cluster does not have "gateway.networking.k8s.io/v1" CRDs installed in /apis discovery
    When the user opens Gateway API Gateways or HTTPRoutes inspection
    Then the Inspector checks cached /apis discovery first and emits explicit status "api_group_not_installed" without issuing failing 404 storms
    And core networking.k8s.io/v1 Ingress and Service views continue operating with zero errors

  @edge @UC-04 @UC-06 @INV-02 @INV-06 @DK-NEW-SURFACES-01
  Scenario Outline: Inspect v3 native Kubernetes and Docker surfaces with version-gated degradation and bounded scrubbing
    Given active runtime surface "<surface_case>" exposing "<upstream_condition>"
    When the user inspects "<surface_case>" via "<native_probe>"
    Then the Inspector emits "<expected_output>" with full provenance metadata in json and yaml lenses
    And zero mutating requests are issued while all sibling cluster and container views remain intact

    Examples:
      | surface_case                    | upstream_condition                                                                 | native_probe                                                                           | expected_output                                                                                   |
      | controller_revision_history     | apps/v1 ControllerRevision snapshots for StatefulSet ledger-db and DaemonSet agent | GET /apis/apps/v1/namespaces/payments/controllerrevisions?limit=100                    | ordered rollout revision history with embedded secret surfaces redacted via 64-hex hmac-sha256    |
      | validating_admission_policy_130 | Kubernetes 1.30+ cluster advertising admissionregistration.k8s.io/v1 policies      | GET /apis/admissionregistration.k8s.io/v1/validatingadmissionpolicies?limit=100 and validatingadmissionpolicybindings?limit=100 | CEL validation expressions, failurePolicy, and bound namespaces from policy and binding listings  |
      | validating_admission_policy_128 | Kubernetes 1.28 cluster where GET /apis/admissionregistration.k8s.io/v1 omits validatingadmissionpolicies | GET /apis/admissionregistration.k8s.io/v1 resource discovery pre-check                   | api_resource_not_available graceful degradation with zero 404 storms and core webhook views intact |
      | csinode_volume_limits           | storage.k8s.io/v1 CSINode on worker-eu-01 with ebs.csi.aws.com allocatable count 25| GET /apis/storage.k8s.io/v1/csinodes?limit=100                                         | per-driver allocatable.count volume attachment ceilings and topology keys                         |
      | gateway_reference_grant         | gateway.networking.k8s.io/v1beta1 ReferenceGrant authorizing cross-namespace route | GET /apis/gateway.networking.k8s.io/v1beta1/namespaces/payments/referencegrants?limit=100 | cross-namespace from/to authorization edges linked into the Kubernetes topology graph          |
      | docker_state_health_log         | Docker container a91f4c2e1b80 containing 12 State.Health.Log probe entries         | GET /v1.43/containers/a91f4c2e1b80/json                                                | bounded last 5 State.Health.Log entries capped at 4096 B each with inline token scrubbing         |

  @bad @edge @scale @UC-04 @INV-03 @DK-CONFIGMAP-LAZY-01
  Scenario: Lazy-truncate oversized 1 MB ConfigMap key at 64 KiB with total_bytes and on-demand handle
    Given ConfigMap "payments/geo-rules" contains key "rules.json" of 1048576 bytes alongside a 48-byte key "mode"
    When the user inspects ConfigMap "payments/geo-rules" under default bounded limits
    Then key "rules.json" emits a 65536-byte prefix preview with "truncated: true", "total_bytes: 1048576", and an on-demand fetch handle
    And sibling key "mode" renders verbatim while client memory stays bounded to O(viewport)

  @happy @UC-04 @INV-03 @DK-PUSHDOWN-01
  Scenario: Render dry-run pushdown explain showing exact native HTTP GET selectors versus local fallback predicates
    Given the user builds a pipeline filtering Pods by label "app=payments-api", phase "Running", and local predicate "container.restartCount > 3"
    When the user invokes pre-scan explain before executing
    Then the Inspector renders the exact HTTP GET request containing server-pushed labelSelector, fieldSelector, and limit=100 separately from local fallback predicate "container.restartCount > 3"
    And meta.executed is false with zero network requests dispatched prior to user confirmation

  @bad @scale @UC-04 @INV-03 @DK-LIST-GATE-01
  Scenario: Gate unbounded cluster-wide all-namespaces (-A) Pod or Event collect with pre-scan warning
    Given the user triggers an explicit full collect on "/api/v1/pods" or "/apis/events.k8s.io/v1/events" across all namespaces without namespace or labelSelector bounds
    When the Inspector evaluates the collect request before execution
    Then the Inspector halts at the pre-scan gate reporting "unbounded_cluster_wide_collect_gated" along with the dry-run explain request and recommended namespace and labelSelector filters
    And zero cluster-wide full-list HTTP requests execute until the user narrows the scope and explicitly confirms execution

  @bad @recovery @scale @UC-04 @INV-06 @DK-APF-429-01
  Scenario: Honor Kubernetes APF HTTP 429 emitting standardized CAP-08 rate_limited meta frame with backoff and circuit breaker
    Given the Kubernetes apiserver throttles a paginated list or Watch request with HTTP 429 Too Many Requests and header "Retry-After: 4"
    When the Inspector receives repeated HTTP 429 responses exceeding the configured backoff ceiling
    Then the Inspector pauses for at least 4000 ms, emits the standardized CAP-08 meta frame rate_limited with retry_after_ms 4000 and circuit_open true to Supervisor, and reports "apf_rate_limited"
    And previously cached Supervisor RAM pages remain intact with zero tight retry storms against the apiserver

  # --- UC-05: Crash Forensics, Multi-Container Logs, Docker Compose Stack & Port Alignment X-Ray ---

  @happy @UC-05 @INV-01 @INV-02 @DK-CRASH-FORENSIC-01
  Scenario: Correlate CrashLoopBackOff OOMKilled exitCode 137, previous logs, init containers, and Warning Events
    Given Pod "payments/ledger-worker-6f8c" is in CrashLoopBackOff with lastState.terminated reason "OOMKilled" exitCode 137, restartCount 4, completed initContainer "migrate", and correlated Warning Events
    When the developer opens Crash Forensics for "payments/ledger-worker-6f8c"
    Then the Inspector correlates exitCode 137, OOMKilled flag, bounded previous=true tail logs (tailLines=200, limitBytes=262144), initContainer states, and Warning Events in json, yaml, timeline, and card lenses
    And zero pods/exec and zero mutating restart requests are executed

  @bad @edge @UC-05 @INV-02 @INV-06 @DK-EVENTS-LEGACY-01
  Scenario Outline: Normalize kubelet legacy events.k8s.io/v1 null timestamps and /api/v1/events fallback field mappings
    Given Kubernetes Event stream "<event_case>" delivers records matching "<wire_shape>"
    When the Inspector ingests Warning Events for Pod "payments/payments-api-7d4b9f-xk2lm"
    Then the Inspector normalizes timestamps and counts from "<normalized_source>" mapping "<field_mapping>" with zero null timestamps and zero fabricated count 0 values
    And correlated Pod forensic timelines and cached Supervisor RAM snapshots remain intact in json, yaml, table, and timeline lenses

    Examples:
      | event_case               | wire_shape                                                                              | normalized_source                     | field_mapping                                         |
      | kubelet_legacy_events_v1 | events.k8s.io/v1 with eventTime null and series null carrying deprecatedLastTimestamp and deprecatedCount 7 | deprecatedLastTimestamp+deprecatedCount | regarding.name and note with count 7                  |
      | core_v1_events_fallback  | /api/v1/events fallback carrying involvedObject.name, message, lastTimestamp, and count 5                   | lastTimestamp+count                     | involvedObject.name to regarding.name and message to note |

  @bad @edge @UC-05 @INV-06 @DK-MULTICONTAINER-400-01
  Scenario: Require explicit container= selection on multi-container Pod logs instead of hitting HTTP 400
    Given Pod "payments/payments-api-7d4b9f" contains two running containers "api" and "envoy-sidecar"
    When the developer requests logs for "payments/payments-api-7d4b9f" without specifying a container name
    Then the Inspector detects multiple containers from Pod spec and prompts with explicit status "container_selection_required" listing ["api", "envoy-sidecar"]
    And zero unhandled HTTP 400 "a container name must be specified" failures occur while Pod metadata remains loaded

  @bad @edge @UC-05 @INV-06 @DK-PREV-LOG-MISSING-01
  Scenario: Surface no_previous_container_logs when container restartCount is 0 while preserving current logs
    Given container "api" inside Pod "payments/payments-api-7d4b9f" has restartCount 0 and active current logs
    When the developer requests previous=true logs for container "api"
    Then the Inspector emits explicit status "no_previous_container_logs" citing restartCount 0 instead of an opaque HTTP 400 error
    And current container logs and Pod status remain readable without losing focus

  @bad @edge @UC-05 @INV-06 @DK-LOG-INIT-WAIT-01
  Scenario: Surface ImagePullBackOff or ContainerCreating with pull Warning Events when container has not started
    Given Pod "payments/checkout-new-9a1b" is waiting in "ImagePullBackOff" so its container log stream is not yet available
    When the developer opens logs for "payments/checkout-new-9a1b"
    Then the Inspector surfaces status "container_not_started" alongside waiting reason "ImagePullBackOff" and correlated Failed/Pulling Warning Events
    And Pod spec, imagePullSecrets references, and container status remain intact in the session

  @bad @edge @scale @UC-05 @INV-03 @DK-MULTILOG-CAP-01
  Scenario: Enforce max_pods_stream=10 ceiling before opening 45 concurrent kubelet log streams
    Given labelSelector "app=payments-worker" matches 45 running Pods across namespace "payments"
    When the developer launches multi-pod live log merger on "app=payments-worker"
    Then the Inspector refuses opening 45 concurrent streams before contacting kubelet, reporting "max_pods_stream_exceeded" with limit 10 and matched count 45
    And any already open log streams continue running undisturbed

  @bad @edge @UC-05 @INV-06 @DK-DELETED-POD-01
  Scenario Outline: Handle concurrently deleted Kubernetes Pod or removed Docker container (HTTP 404) without crashing parent views
    Given "<target_case>" ("<resource_name>") appeared in a cached list but is terminated and removed before drill-down
    When the developer drills into "<resource_name>" and receives HTTP 404 Not Found
    Then the Inspector emits explicit status "resource_not_found" with vanished URI "<vanished_uri>"
    And the "<parent_view>" remains intact in Supervisor RAM with "<resource_name>" marked stale

    Examples:
      | target_case              | resource_name                | vanished_uri                                         | parent_view               |
      | deleted_kubernetes_pod   | Pod payments/ephemeral-job-42| k8s://prod-eu-west/ns/payments/pods/ephemeral-job-42 | parent workload pod list  |
      | removed_docker_container | Docker container c44d9a1e0012| docker://local-engine/containers/c44d9a1e0012        | parent container list     |

  @happy @UC-05 @INV-02 @DK-COMPOSE-STACK-01
  Scenario: Assemble Docker Compose project topology, networks, volumes, healthchecks, and redacted env matrix
    Given Docker containers carry labels "com.docker.compose.project=payments", "com.docker.compose.service", and "com.docker.compose.depends_on" across services "api", "worker", and "redis"
    When the developer inspects the Docker Compose stack "payments"
    Then the Inspector reconstructs the project service graph, attached Docker networks, mounted volumes, healthcheck states, and smart-redacted env matrix in json, yaml, graph, and table lenses
    And zero Compose CLI writes and zero container restarts are triggered

  @happy @UC-05 @INV-02 @INV-05 @DK-PORT-XRAY-01
  Scenario Outline: Audit port bindings and alignment independently per active runtime without cross-runtime coupling
    Given a single-runtime "<runtime_mode>" session where "<sibling_state>" and "<port_setup>"
    When the developer runs the "<analyzer_id>" Port Alignment X-Ray
    Then the Inspector reports "<expected_report>" emitting structured provenance in json, yaml, table, and graph lenses
    And zero requests are dispatched to the absent sibling runtime

    Examples:
      | runtime_mode    | sibling_state          | port_setup                                                                                               | analyzer_id | expected_report                                                                           |
      | kubernetes_only | no local Docker daemon | Service payments-api targets named port http over TCP matching Pod containerPort 8080 named http        | Q2.3        | verified Kubernetes Service port, named/numeric targetPort, and TCP/UDP/SCTP alignment    |
      | docker_only     | no kubeconfig present  | Docker container api publishes 127.0.0.1:8080->8080/tcp and 0.0.0.0:9090->9090/tcp over negotiated API  | Q2.4        | Docker loopback versus wildcard 0.0.0.0 bindings, ExposedPorts check, and port conflicts  |

  @bad @edge @UC-05 @INV-02 @INV-06 @DK-PORT-MISMATCH-01
  Scenario: Flag unresolvable named targetPort and protocol mismatch while marking undeclared containerPort as informational_undeclared
    Given Service "broken-named" targets named port "metrics-v2" absent from backend Pods, Service "proto-drift" targets port 5353 over UDP while Pod declares TCP, and Service "numeric-valid" targets numeric port 8080 on a Pod with no declared containerPort
    When the developer runs Kubernetes Service-to-Pod Port Alignment X-Ray
    Then the Inspector flags "broken-named" as "named_target_port_unresolved" and "proto-drift" as "protocol_mismatch" (UDP versus TCP)
    And Service "numeric-valid" is classified as "informational_undeclared" rather than a false-positive mismatch error while preserving all Service and Pod records

  # --- UC-06: Pod Scheduling, Stuck Finalizers, Rollout Diffs, Node Drain/PDB Pre-Checks & Traffic/Storage Topology ---

  @happy @UC-06 @INV-02 @DK-PENDING-ANALYZE-01
  Scenario: Diagnose Pending and Evicted Pod root causes from taints, nodeAffinity, ResourceQuota, Pending PVC, and FailedScheduling events
    Given Pod "payments/ml-batch-0" is in phase Pending with a FailedScheduling event citing untolerated taint "gpu=true:NoSchedule" and a Pending PVC "ml-cache-pvc"
    When the operator runs the Why-is-Pending Scheduling Analyzer
    Then the Inspector correlates Node taints, Pod tolerations and nodeAffinity, namespace ResourceQuota and LimitRange headroom, PVC phase, and FailedScheduling events
    And root causes emit in json, yaml, card, and table lenses with exact blocking object references

  @bad @edge @UC-06 @INV-06 @DK-RESOURCEQUOTA-NS-01
  Scenario: Succeed listing namespace-scoped ResourceQuotas when cluster-scoped /api/v1/resourcequotas returns HTTP 403
    Given the Kubernetes caller receives HTTP 403 Forbidden on cluster-scoped GET /api/v1/resourcequotas while holding list permission inside namespace "prod"
    When the operator inspects ResourceQuota headroom for namespace "prod"
    Then the Inspector queries namespace-scoped GET /api/v1/namespaces/prod/resourcequotas?limit=100 directly and emits complete hard and used ResourceQuota records
    And cluster-scoped 403 denials remain isolated without failing namespace-scoped ResourceQuota and LimitRange inspection

  @bad @edge @UC-06 @INV-06 @DK-FINALIZER-STUCK-01
  Scenario: Surface stuck Terminating Namespace, Pod, or PVC with blocking finalizers, failing APIService, or Fail webhook
    Given Namespace "legacy-billing" has a non-null deletionTimestamp with status phase "Terminating", finalizer "kubernetes", and an unavailable APIService "v1beta1.metrics.legacy.io" plus a failurePolicy Fail ValidatingWebhookConfiguration
    When the operator runs the Stuck-Terminating Blocker X-Ray
    Then the Inspector reports status "terminating_blocked" listing exact metadata.finalizers, failing APIService references, and blocking admission webhooks
    And zero finalizer-removal PATCH and zero force-delete requests are issued while all cluster objects remain untouched

  @happy @UC-06 @INV-02 @DK-ROLLOUT-DIFF-01
  Scenario: Compare Deployment rollout ReplicaSet revisions and surface ProgressDeadlineExceeded condition
    Given Deployment "payments/payments-api" has ReplicaSet revision 11 (image 1.14.1, ready) and revision 12 (image 1.14.2, 0 ready) with Deployment condition Progressing False reason "ProgressDeadlineExceeded"
    When the operator runs the Deployment Rollout Revision Analyzer
    Then the Inspector orders ReplicaSet lineage by "deployment.kubernetes.io/revision", diffs image tags, container args, probes, and redacted env keys between revisions 11 and 12, and flags "ProgressDeadlineExceeded"
    And zero rollout undo and zero patch mutations are executed while output renders in json, yaml, table, and diff lenses

  @bad @edge @UC-06 @INV-01 @INV-06 @DK-DRAIN-PDB-01
  Scenario: Pre-check Node drain impact flagging zero-disruption PodDisruptionBudgets and local-storage pods with zero mutations
    Given Node "worker-eu-01" hosts Pod "payments/ledger-0" protected by PodDisruptionBudget "ledger-pdb" with disruptionsAllowed equal to 0 and unhealthyPodEvictionPolicy "IfHealthyBudget", plus Pod "payments/scratch-job" mounting emptyDir local storage
    When the operator runs the read-only Node Drain Safety Pre-Check on "worker-eu-01"
    Then the Inspector reports "drain_blocked_by_pdb" citing "ledger-pdb" (disruptionsAllowed 0, unhealthyPodEvictionPolicy IfHealthyBudget) and flags "scratch-job" for local-storage impact
    And zero cordon, taint, eviction, and drain requests are sent while Node schedulable state remains unchanged

  @bad @edge @UC-06 @INV-01 @INV-06 @DK-DRAIN-EDGE-01
  Scenario Outline: Evaluate Node drain edge cases including unmanaged pods, mirror pods, local PVs, multi-PDB conflicts, AlwaysAllow, and cluster PDB 403 fallback
    Given Node "worker-eu-01" hosts drain edge case "<drain_case>" described by "<pod_condition>"
    When the operator runs the read-only Node Drain Safety Pre-Check on "worker-eu-01"
    Then the Inspector emits drain finding "<expected_finding>" with overall verdict "<expected_verdict>"
    And zero cordon, taint, eviction, and drain requests are sent while Node schedulable state and cached cluster snapshots remain unchanged

    Examples:
      | drain_case                  | pod_condition                                                                                               | expected_finding                     | expected_verdict                      |
      | standalone_unmanaged_pod    | Pod payments/adhoc-debug with empty ownerReferences                                                         | standalone_unmanaged_pod             | blocked_standalone_unmanaged_pod      |
      | static_mirror_pod           | Static mirror Pod kube-system/kube-apiserver-worker-01 with annotation kubernetes.io/config.mirror          | static_mirror_pod                    | skipped_static_mirror_pod             |
      | local_persistent_volume     | Pod payments/clickhouse-0 bound to PersistentVolume declaring spec.local                                    | local_persistent_volume              | blocked_local_persistent_volume       |
      | multi_pdb_conflict          | Pod payments/ledger-0 matched simultaneously by two overlapping PodDisruptionBudgets                        | multi_pdb_conflict                   | drain_blocked_multi_pdb_conflict      |
      | unhealthy_pod_always_allow  | Non-Ready Pod payments/worker-0 under PDB with disruptionsAllowed 0 and unhealthyPodEvictionPolicy AlwaysAllow | unhealthy_pod_evictable_always_allow | evictable_unhealthy_always_allow      |
      | cluster_pdb_403_fallback    | Cluster-scoped GET /apis/policy/v1/poddisruptionbudgets returns HTTP 403 and restricted-ops denies PDB list | incomplete_pdb_visibility            | blocked_and_incomplete_pdb_visibility |

  @happy @UC-06 @INV-02 @DK-TOPO-GRAPH-01
  Scenario: Build end-to-end Ingress, Service, EndpointSlice, Pod, Node, and PVC/PV topology graph with lens_bindings
    Given namespace "payments" routes Ingress "payments-ing" through Service "payments-api" and EndpointSlice "payments-api-9xk2p" to Pod "payments-api-7d4b9f" on Node "worker-eu-01" mounting PVC "ledger-data" bound to PV "pv-001"
    When the architect opens the Kubernetes Topology Graph for "payments"
    Then the Inspector emits typed topology nodes and directed edges linking Ingress, Service, EndpointSlice, Pod, Node, PVC, and PV
    And output metadata includes valid meta.lens_bindings.graph paths rendering in json, yaml, graph, and table lenses

  @bad @edge @UC-06 @INV-06 @DK-DANGLING-SVC-01
  Scenario: Flag Kubernetes Service with zero ready EndpointSlice addresses as zero_ready_endpoints
    Given Service "payments/legacy-checkout" selects label "app=checkout-v1" which matches 0 ready addresses across discovery.k8s.io/v1 EndpointSlices
    When the operator inspects Services or builds the namespace traffic topology
    Then the Inspector flags "payments/legacy-checkout" with explicit status "zero_ready_endpoints" and its unmatched selector map
    And healthy sibling Services in the topology graph retain their ready endpoint edges intact

  @edge @scale @UC-06 @INV-03 @DK-TRAVERSE-REV-01
  Scenario: Execute reverse traversal from Node to Pods via fieldSelector and VolumeAttachments via paginated client filter with zero eager scans
    Given Kubernetes Node "worker-eu-01" hosts 35 Pods and 4 VolumeAttachments in a 200-node cluster
    When the operator invokes reverse traversal from Node "worker-eu-01"
    Then the Inspector enumerates dependent categories from metadata first with zero upfront log fetches and zero stat fetches, querying Pods via server-side fieldSelector=spec.nodeName=worker-eu-01 and VolumeAttachments via bounded paginated client-side spec.nodeName filtering
    And zero unindexed server-side fieldSelector errors and zero eager full-cluster log scans occur

  @bad @edge @UC-06 @INV-01 @INV-05 @INV-06 @DK-ORPHAN-PVC-01
  Scenario Outline: Surface storage waste independently per active runtime without mixing units or issuing prune calls
    Given a single-runtime "<runtime_mode>" session where "<sibling_state>" and "<storage_condition>"
    When the operator runs the "<analyzer_id>" Storage Waste audit
    Then the Inspector surfaces "<expected_findings>" with "<unit_guarantee>" and zero cross-runtime requests
    And zero PVC delete, Docker prune, and cache-purge requests are issued while all storage objects remain untouched

    Examples:
      | runtime_mode    | sibling_state          | storage_condition                                                                                                   | analyzer_id | expected_findings                                                 | unit_guarantee                                                            |
      | kubernetes_only | no local Docker daemon | namespace payments contains Pending PVC archive-pvc and Lost PVC stale-pvc                                          | Q5.1        | pvc_pending and pvc_lost in a dedicated non-treemap orphan table  | K8s treemap remains strictly memory_bytes with zero disk bytes mixed in   |
      | docker_only     | no kubeconfig present  | Docker negotiated GET /v{api_version}/system/df?type=build-cache reports dangling images, volumes, and 6.4 GB cache | Q5.3        | reclaimable Docker image, volume, and BuildKit cache byte totals  | Docker treemap remains strictly disk_bytes with zero RAM bytes mixed in   |

  # --- UC-07: Live Kubernetes Watch Streams, Docker Nanosecond Events & Safe Delta Telemetry ---

  @happy @UC-07 @INV-02 @DK-WATCH-01
  Scenario: Maintain incremental Kubernetes Watch with allowWatchBookmarks and Docker /events nanosecond cursor
    Given an active session is streaming Kubernetes Pod events in namespace "payments" and Docker lifecycle events on "local-engine"
    When upstream objects update and bookmark events arrive
    Then the Kubernetes Watch opens with watch=true&allowWatchBookmarks=true advancing resourceVersion incrementally while Docker GET /v{api_version}/events persists a lossless nanosecond cursor
    And incremental deltas emit ordered typed records in json, yaml, stream, and timeline lenses

  @bad @recovery @UC-07 @INV-04 @INV-06 @DK-WATCH-410-01
  Scenario: Recover deterministically from Kubernetes Watch HTTP 410 Gone emitting CAP-07 reset_snapshot meta frame
    Given an active Kubernetes Watch stream receives an ERROR status event with HTTP 410 Gone because its resourceVersion was compacted in etcd
    When the Inspector handles the 410 Gone Watch expiry
    Then the Inspector performs at most 1 bounded paginated relist to acquire a fresh resourceVersion, emits the standardized CAP-07 "reset_snapshot" meta frame to Supervisor before resuming incremental deltas, and records "watch_resynced"
    And zero tight relist retry loops occur and previously cached Supervisor RAM state is replaced atomically without corruption

  @bad @recovery @UC-07 @INV-04 @INV-06 @DK-WATCH-EOF-01
  Scenario: Reconnect from last_resource_version on silent Watch TCP EOF and open circuit breaker after 3 consecutive EOFs
    Given an active Kubernetes Watch stream at last_resource_version "48291109" experiences silent TCP EOF half-open drops without an HTTP 410 Gone error frame
    When the Inspector observes consecutive silent TCP EOF closures on the Watch stream
    Then the Inspector emits "watch_transport_eof", reconnects once from last_resource_version "48291109", and trips the Watch breaker after 3 consecutive EOFs reporting "watch_eof_circuit_open"
    And previously cached Supervisor RAM Pod snapshots remain intact with zero infinite tight reconnect loops

  @bad @UC-07 @INV-03 @DK-POLL-FLOOR-01
  Scenario: Reject telemetry poll interval below 5 seconds on production profile before scheduling any timer
    Given connection profile "prod-eu-west" has environment tier set to "prod" with minimum poll floor 5 seconds
    When the operator configures delta telemetry with a poll interval of 2 seconds
    Then the Inspector rejects the configuration with "poll_interval_below_prod_floor" citing the 5-second minimum
    And zero background polling timers and zero upstream stats requests are scheduled

  @bad @recovery @UC-07 @INV-04 @INV-06 @DK-POLL-PAUSE-01
  Scenario Outline: Auto-pause delta telemetry after 3 consecutive upstream failures while preserving Supervisor RAM ring
    Given delta telemetry has collected 12 valid time-window snapshots in Supervisor RAM
    When the next 3 consecutive telemetry ticks fail due to "<failure_mode>" ("<failure_detail>")
    Then the Inspector automatically transitions telemetry state to "tracker_paused_after_failures" after the 3rd consecutive failure and halts further polling
    And all 12 previously collected snapshots remain readable in the Supervisor RAM ring buffer

    Examples:
      | failure_mode                  | failure_detail                                     |
      | consecutive_upstream_timeouts | 3 consecutive request timeouts exceeding tick cap  |
      | consecutive_http_503_errors   | 3 consecutive HTTP 503 Service Unavailable replies |

  @bad @UC-07 @INV-06 @DK-METRICS-UNAVAIL-01
  Scenario: Degrade explicitly when Kubernetes metrics.k8s.io/v1beta1 is absent while preserving static requests and limits
    Given the "prod-eu-west" cluster does not expose API group "metrics.k8s.io/v1beta1" in /apis discovery
    When the operator opens Node and Pod live resource metrics or capacity footprint views
    Then the Inspector reports "metrics_server_unavailable" for live CPU and memory usage fields without retrying failed 404 requests
    And static Pod CPU/memory requests, limits, and Node allocatable capacities remain fully populated

  # --- UC-08: Effective Transitive RBAC, Workload Security Posture, NetworkPolicy Reachability & Cross-Context Drift Diff ---

  @happy @security @UC-08 @INV-02 @INV-05 @DK-RBAC-AUDIT-01
  Scenario Outline: Audit security posture independently per active runtime without cross-runtime coupling
    Given a single-runtime "<runtime_mode>" session where "<sibling_state>" and "<posture_fixture>"
    When the security auditor runs the "<analyzer_id>" Security Posture Audit
    Then the Inspector emits "<expected_findings>" with exact provenance in json, yaml, and table lenses
    And zero requests are dispatched to the absent sibling runtime and zero upstream objects are modified

    Examples:
      | runtime_mode    | sibling_state          | posture_fixture                                                                                                | analyzer_id | expected_findings                                                                                       |
      | kubernetes_only | no local Docker daemon | namespace payments has wildcard RoleBinding for ops-bot and privileged Pod with hostPath and missing seccomp   | Q4.1        | transitive RBAC graph, wildcard grants, PodSecurity violations, and privileged/hostPath/seccomp issues  |
      | docker_only     | no kubeconfig present  | Docker container exposes 0.0.0.0:5432->5432/tcp, runs privileged as root, and mounts /var/run/docker.sock      | Q4.4        | wildcard 0.0.0.0 bind, privileged/root container, and docker.sock mount posture findings                |

  @bad @security @UC-08 @INV-06 @DK-RBAC-CLUSTER-DENIED-01
  Scenario: Mark namespace RBAC incomplete when ClusterRoles returns HTTP 403 for a namespaced RoleBinding referencing ClusterRole
    Given the auditor holds list rights on namespaced Roles and RoleBindings in "payments" where RoleBinding "ops-cr-rb" references roleRef.kind "ClusterRole" "platform-admin", while ClusterRoles and ClusterRoleBindings return HTTP 403
    When the auditor runs the Effective RBAC Matrix audit
    Then the Inspector sets "cluster_rbac_scope: permission_denied", marks "namespace_rbac_complete: false", and flags RoleBinding "ops-cr-rb" with "unresolved_cluster_role_403" rather than claiming complete accuracy
    And resolved namespaced ServiceAccount -> RoleBinding -> Role findings in "payments" still emit accurately alongside exact unresolved_binding_count

  @bad @security @UC-08 @INV-02 @INV-06 @DK-RBAC-AGGREGATION-01
  Scenario Outline: Handle ClusterRole aggregationRule tracing when cluster roles are readable and RoleBinding incompleteness when ClusterRoles returns HTTP 403
    Given a Kubernetes RBAC audit scenario "<rbac_case>" where "<cluster_role_state>"
    When the security auditor runs Effective Transitive RBAC Resolution in Q4.1
    Then the Inspector emits "<expected_result>" with exact subject-to-role provenance in json, yaml, table, and graph lenses
    And zero cluster RBAC objects are mutated while all resolved namespaced bindings remain intact

    Examples:
      | rbac_case                             | cluster_role_state                                                                                                                    | expected_result                                                                                                 |
      | clusterroles_accessible_aggregation   | GET /apis/rbac.authorization.k8s.io/v1/clusterroles?limit=100 succeeds and ClusterRole edit defines aggregationRule.clusterRoleSelectors | aggregated_from_cluster_roles lists matching contributors system:aggregate-to-edit and custom:payments-metrics-reader with namespace_rbac_complete true |
      | clusterroles_403_rolebinding_incomplete | GET /apis/rbac.authorization.k8s.io/v1/clusterroles?limit=100 returns HTTP 403 while RoleBinding ops-cr-rb targets ClusterRole platform-admin | namespace_rbac_complete false, unresolved_binding_count 1, and unresolved_cluster_role_403 on ops-cr-rb          |

  @happy @security @UC-08 @INV-02 @DK-NETPOL-REACH-01
  Scenario: Compute NetworkPolicy effective ingress and egress reachability matrix across permitted namespaces and flag unprotected namespaces
    Given permitted namespaces include "payments" enforcing NetworkPolicies restricting ingress to "payments-api" from "ingress-nginx" and "analytics-tmp" having 0 NetworkPolicies
    When the architect runs the NetworkPolicy Effective Reachability audit querying permitted namespaces, NetworkPolicies, Pods, and CNI discovery
    Then the Inspector computes source_egress_verdict intersected with target_ingress_verdict into effective_verdict across podSelector, namespaceSelector, ipBlock, and ports while flagging "analytics-tmp" as "unprotected_namespace"
    And results emit structured reachability matrices with CNI enforcement metadata in json, yaml, table, and graph lenses

  @bad @security @edge @UC-08 @INV-02 @INV-06 @DK-NETPOL-INTERSECT-01
  Scenario: Compute effective_verdict deny when source egress allows traffic but target ingress denies it
    Given Pod "payments/billing-worker" matches an egress NetworkPolicy allowing TCP port 5432 to "payments/ledger-db" (source_egress_verdict "allow") while "payments/ledger-db" enforces an ingress NetworkPolicy denying "billing-worker" (target_ingress_verdict "deny")
    When the security auditor evaluates NetworkPolicy reachability from "payments/billing-worker" to "payments/ledger-db" on TCP port 5432
    Then the Inspector computes effective_verdict "deny" with denied_by "target_ingress" citing both matching egress and ingress NetworkPolicies
    And zero false-positive allow edges are emitted while all inspected Pod and NetworkPolicy snapshots remain untouched in Supervisor RAM

  @bad @security @edge @UC-08 @INV-06 @DK-NETPOL-CNI-01
  Scenario Outline: Surface CNI enforcement caveats for Flannel non-enforcement and Cilium/Calico override policies
    Given cluster CNI discovery identifies "<cni_case>" via "<cni_signal>"
    When the auditor runs the NetworkPolicy Effective Reachability audit
    Then the Inspector emits CNI enforcement metadata status "<expected_status>" with cni_override_policies_present "<override_flag>"
    And standard NetworkPolicy reachability findings remain preserved in json, yaml, table, and graph lenses with zero cluster mutations

    Examples:
      | cni_case    | cni_signal                                                        | expected_status             | override_flag |
      | flannel_cni | kube-system kube-flannel-ds DaemonSet with zero policy controller | not_enforced_flannel        | false         |
      | cilium_cni  | CiliumNetworkPolicy CRDs discovered in /apis                      | enforced_with_cni_overrides | true          |
      | calico_cni  | Calico GlobalNetworkPolicy CRDs discovered in /apis               | enforced_with_cni_overrides | true          |

  @bad @edge @security @UC-08 @INV-06 @DK-NETPOL-DEFAULTDENY-01
  Scenario: Flag Pod isolated by default-deny NetworkPolicy blocking DNS UDP/53 or target Service port
    Given namespace "payments" applies a default-deny-all egress NetworkPolicy with no egress exception for UDP port 53 or TCP port 5432
    When the auditor evaluates NetworkPolicy reachability for Pod "payments/payments-api-7d4b9f"
    Then the Inspector flags explicit findings "default_deny_blocks_dns_udp_53" and "egress_port_blocked" citing the exact enforcing NetworkPolicy name
    And zero NetworkPolicy edits are executed while all inspected Pod and Policy snapshots remain intact

  @isolation @security @UC-08 @INV-05 @DK-DRIFT-01
  Scenario: Diff staging versus prod snapshots strictly in Supervisor RAM with keyed 64-hex hmac-sha256 and zero Inspector coupling
    Given independent read-only Inspector sessions for "staging-eu" and "prod-eu-west" have emitted Deployment, Helm revision, NetworkPolicy, ConfigMap, and redacted Secret snapshots to Supervisor RAM
    When the architect runs Cross-Context Drift Diff between "staging-eu" and "prod-eu-west"
    Then the diff computes image tag drift, Helm revision drift, NetworkPolicy differences, and keyed 64-hex hmac-sha256 redacted_secret fingerprint mismatches strictly inside Supervisor RAM using a shared ephemeral RAM comparison key with zero direct calls between Inspectors
    And zero plaintext Secret bytes and zero truncated hashes appear in the diff output across json, yaml, diff, and table lenses

  @bad @isolation @UC-08 @INV-05 @INV-06 @DK-DRIFT-STALE-01
  Scenario: Refuse partial misleading drift diff when one cluster snapshot is incomplete or RBAC-failed
    Given the "staging-eu" snapshot is complete in Supervisor RAM while the "prod-eu-west" snapshot failed midway with RBAC HTTP 403 on Deployments and NetworkPolicies
    When the user requests a Cross-Context Drift Diff between those two snapshots
    Then the Supervisor-level diff halts with "incomplete_snapshot" listing the exact missing resource categories on "prod-eu-west" instead of reporting false deletions
    And the valid "staging-eu" snapshot remains intact in Supervisor RAM

  @isolation @UC-08 @INV-05 @DK-DECOUPLED-01
  Scenario: Emit pure Docker and Kubernetes metadata with zero calls to database Inspectors or embedded business aliases
    Given a Pod in namespace "payments" mounts ConfigMap "orders-db-host" and carries label "cost-center=cc-402"
    When the Inspector emits Pod, ConfigMap, and Service records to the Supervisor
    Then the Inspector executes zero imports, zero RPCs, and zero queries against PostgreSQL and peer Inspectors while applying zero hardcoded business alias mappings
    And emitted values contain strictly raw Docker and Kubernetes fields with provenance metadata

  # --- UC-09: Daily Data Analyst Profiling, Structured JSON Log Schema, Byte-Bounded Semi-Joins & Cross-NS Search ---

  @happy @scale @UC-09 @INV-02 @INV-03 @DK-STATS-01
  Scenario Outline: Compute bounded streaming meta.stats per runtime with unit-pure pie, chart, treemap, and analytics lens_bindings
    Given "<runtime_scope>" holds "<collection_scale>" inspected strictly over "<protocol>"
    When the data analyst invokes bounded streaming meta.stats profiling on "<runtime_scope>"
    Then the Inspector computes "<profile_metrics>" in fixed streaming memory with unit-pure treemap weight "<treemap_unit>"
    And output includes valid meta.lens_bindings for pie, chart, treemap, and analytics alongside json and yaml lenses

    Examples:
      | runtime_scope           | collection_scale                               | protocol       | profile_metrics                                              | treemap_unit |
      | kubernetes_ns_payments  | 4000 Pods and 25000 Events in namespace payments | k8s-https-ro   | pod phase counts, restart histograms, and Warning Event reasons | memory_bytes |
      | docker_local_engine     | 60 containers and 120 images on local-engine   | docker-http-ro | container state counts, published port count histograms, and image sizes | disk_bytes   |

  @isolation @edge @UC-09 @INV-02 @INV-05 @DK-UNIT-PURITY-01
  Scenario Outline: Enforce single-runtime isolation and treemap unit purity across Kubernetes-only and Docker-only sessions
    Given single-runtime workspace "<runtime_case>" where "<runtime_setup>"
    When the analyst opens footprint profiling and capacity analysis on "<runtime_case>"
    Then the Inspector executes strictly over protocol "<protocol>" emitting a unit-pure treemap weighted exclusively by "<weight_field>"
    And "<isolation_invariant>"

    Examples:
      | runtime_case             | runtime_setup                                                     | protocol       | weight_field | isolation_invariant                                                                              |
      | k8s_only_memory_treemap  | Kubernetes profile prod-eu-west is active and Docker daemon is absent | k8s-https-ro   | memory_bytes | zero Docker disk bytes mix into the treemap and absent Docker daemon causes zero K8s failures    |
      | docker_only_disk_treemap | Docker profile local-engine is active and host kubeconfig is absent   | docker-http-ro | disk_bytes   | zero Kubernetes RAM bytes mix into the treemap and absent kubeconfig causes zero Docker failures |

  @bad @security @scale @UC-09 @INV-03 @DK-STATS-PII-01
  Scenario: Suppress rare categorical values below privacy_k=5 into "other" in fixed streaming memory over 100000 events
    Given an Event stream of 100000 records contains rare user-specific pod names and unique error tokens occurring fewer than 5 times each
    When the data analyst runs streaming meta.stats with default privacy_k=5
    Then every distinct categorical value occurring fewer than 5 times is folded into bucket "other" so zero rare identifying strings leak into shared profiles
    And profiling memory stays bounded to fixed streaming sketch structures without materializing all 100000 events in RAM

  @happy @UC-09 @INV-02 @INV-03 @DK-LOG-SCHEMA-01
  Scenario: Infer nested JSON container log schema, union type drift, and label drift on bounded 1000-line sample
    Given container "api" emits JSON logs where field "latency_ms" appears as int64 in 920 lines and string in 80 lines across a bounded 1000-line sample
    When the data analyst runs Structured JSON Container Log Schema & Label Drift Inference
    Then the Inspector scans at most 1000 lines, emits all observed nested field paths with presence ratios, and flags union type drift ["int64", "string"] on "latency_ms"
    And output renders in json, yaml, tree, table, and analytics lenses within bounded RAM

  @bad @edge @UC-09 @INV-06 @DK-LOG-NONJSON-01
  Scenario: Report exact json_line_ratio on mixed or plain-text stacktrace logs without parser crash
    Given a 1000-line container log sample contains 350 valid JSON lines interleaved with 650 multi-line plain-text panic stacktraces
    When the data analyst runs Structured JSON Log Schema Inference on that sample
    Then the Inspector parses the 350 JSON lines without crashing, reports exact "json_line_ratio: 0.35" and "non_json_lines: 650", and flags "mixed_log_format"
    And the underlying raw log stream preview remains intact for inspection

  @isolation @scale @UC-09 @INV-05 @DK-SEMIJOIN-01
  Scenario Outline: Bind Supervisor $var via deterministic Kubernetes semi-join strategy with zero Inspector coupling
    Given Supervisor RAM holds typed string variable "<var_name>" containing 24 values produced by an upstream pipeline step
    When the data analyst runs a Kubernetes Pod semi-join using strategy "<join_mode>"
    Then the Inspector executes "<native_strategy>" without importing and without calling the originating Inspector
    And matching Pod records emit with provenance metadata and executed pushdown plan in json, yaml, and table lenses

    Examples:
      | join_mode             | var_name          | native_strategy                                                               |
      | label_in_pushdown     | $failing_services | set-based labelSelector=app in (...) with limit=100                           |
      | exact_pod_name_lookup | $failing_pod_ids  | bounded concurrent GET /api/v1/namespaces/payments/pods/{name} at concurrency 4 |

  @bad @UC-09 @INV-05 @DK-SEMIJOIN-TYPE-01
  Scenario: Reject Supervisor $var element type mismatch before issuing any Docker or Kubernetes API request
    Given Supervisor variable "$order_timestamps" holds typed timestamp elements rather than valid Kubernetes label or Pod name strings
    When the data analyst attempts to bind "$order_timestamps" into a Kubernetes labelSelector semi-join
    Then the Inspector rejects the semi-join before opening any network request with "semijoin_type_mismatch" citing both source type "timestamp" and required target type "string"
    And zero HTTP requests are dispatched and "$order_timestamps" remains unmodified in Supervisor RAM

  @bad @scale @UC-09 @INV-03 @DK-SELECTOR-BYTES-01
  Scenario: Deterministically split multi-item $var labelSelector exceeding 4096 encoded bytes into bounded chunks preventing HTTP 414
    Given Supervisor variable "$long_release_ids" contains 90 distinct 63-character Kubernetes label values whose URL-encoded labelSelector exceeds 4096 bytes despite count being under 500
    When the data analyst runs a set-based labelSelector semi-join with "$long_release_ids"
    Then the Inspector automatically splits the multi-item "$long_release_ids" list before dispatch into explicit bounded chunks with max_chunk_uri_bytes <= 4096, chunk_count >= 2, and http_414_prevented true
    And zero HTTP 414 URI Too Long responses occur while prior pipeline results remain preserved in Supervisor RAM

  @bad @scale @UC-09 @INV-03 @DK-SELECTOR-SINGLE-OVERFLOW-01
  Scenario: Deterministically refuse a single unchunkable $var predicate exceeding 4096 encoded URI bytes before dispatch
    Given a single unchunkable Supervisor "$var" predicate produces an encoded selector URI of 4620 bytes exceeding the 4096-byte ceiling
    When the data analyst invokes a Kubernetes labelSelector pushdown with that single oversized predicate
    Then the Inspector refuses execution prior to transport dispatch with "selector_uri_byte_limit_exceeded" reporting encoded byte length 4620 and ceiling 4096
    And zero network requests are dispatched while prior Supervisor RAM variables and pipeline outputs remain intact

  @bad @recovery @UC-09 @INV-04 @INV-06 @DK-SEARCH-TIMEOUT-01
  Scenario: Return verified partial hits with truncated, timed_out, and not_scanned namespaces on cross-namespace search timeout
    Given a bounded cross-namespace Kubernetes search scans 12 permitted namespaces with a 5-second budget while skipping redacted Secret values
    When namespace "legacy-archive" times out at 5 seconds after 4 namespaces completed and 7 remain unvisited
    Then the Inspector returns all verified hits from the 4 completed namespaces with "truncated: true", marks "legacy-archive" as "timed_out", and marks the 7 unvisited namespaces as "not_scanned"
    And zero redacted Secret values are scanned and unvisited namespaces are never misreported as having 0 matches

  @edge @UC-09 @INV-02 @DK-QUANTITY-PREC-01
  Scenario Outline: Preserve exact int64 Kubernetes quantities and 64-bit Docker byte counters without floating-point drift
    Given an inspected resource reports metric "<field>" with raw native quantity "<raw_value>" of native unit "<native_type>"
    When the Inspector parses and emits that record to Supervisor RAM and json or yaml lenses
    Then the emitted value equals exact integer "<expected_int64>" with native type metadata "<native_type>"
    And zero IEEE-754 floating-point rounding and zero binary-versus-decimal unit drift occur

    Examples:
      | field               | raw_value        | native_type             | expected_int64   |
      | cpu_request         | 250m             | k8s_quantity_millicores | 250              |
      | memory_limit        | 1536Mi           | k8s_quantity_bytes      | 1610612736       |
      | pvc_capacity        | 2Ti              | k8s_quantity_bytes      | 2199023255552    |
      | docker_net_rx_bytes | 9007199254740993 | docker_uint64_bytes     | 9007199254740993 |

  # --- UC-10: Deterministic Stream Cancellation, OIDC Exec-Plugin Timeouts & Vault Fail-Closed Hygiene ---

  @bad @recovery @UC-10 @INV-04 @DK-CANCEL-01
  Scenario Outline: Abort in-flight Watch, log merger, tar preview, or paginated list within 1 second keeping Supervisor RAM intact
    Given the workspace holds cached Pod and Compose snapshots in Supervisor RAM while "<operation_kind>" ("<active_stream>") is in flight
    When the user triggers cancellation on "<operation_kind>"
    Then the Inspector aborts the active HTTP request and closes the upstream socket within 1 second reporting "operation_cancelled"
    And interactive input stays unblocked while all previously cached Supervisor RAM snapshots remain intact and uncorrupted

    Examples:
      | operation_kind             | active_stream                                |
      | kubernetes_watch_stream    | Pod Watch stream on namespace payments       |
      | multi_pod_log_merger       | 8-pod concurrent kubelet log merger          |
      | docker_archive_tar_preview | uncompressed POSIX tar preview on a91f4c2e1b80 |
      | paginated_pod_list         | page 4 continue-token Pod list fetch         |

  @bad @recovery @UC-10 @INV-04 @INV-06 @DK-OIDC-EXPIRE-01
  Scenario: Abort hung OIDC or exec-credential plugin at 10-second timeout on HTTP 401 with zero retry storms
    Given a Kubernetes session holding cached namespace snapshots receives HTTP 401 Unauthorized and invokes a kubeconfig exec-credential OIDC helper that hangs indefinitely
    When the exec-credential invocation reaches the 10-second timeout ceiling
    Then the Inspector terminates the hung credential subprocess, reports "oidc_exec_timeout", and halts with zero automatic retry storms
    And all previously cached Supervisor RAM snapshots remain readable until the user re-authenticates

  @bad @security @UC-10 @INV-01 @DK-VAULT-01
  Scenario Outline: Fail closed on locked credential vault or unreadable client key with zero secret bytes logged
    Given credential failure condition "<vault_case>" where "<credential_fault>"
    When the user attempts to open the Docker & Kubernetes Inspector session
    Then the Inspector fails closed with "<expected_error>" and opens zero network sockets
    And zero plaintext tokens, zero client private-key bytes, and zero vault passphrases appear in logs, error notices, and workspace history

    Examples:
      | vault_case              | credential_fault                                | expected_error           |
      | locked_credential_vault | prod-eu-west credential vault is locked         | vault_secret_unavailable |
      | unreadable_client_key   | kubeconfig client-key-data file is unreadable   | client_key_unreadable    |
