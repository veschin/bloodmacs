/* Lazy dlopen GnuTLS C bridge for Bloodmacs (`libgnutls.so.30`, 1:1 `emacs/src/gnutls.c`).
 * Eliminates eager dynamic linking of `libgnutls.so.30` (~0.85 ms ELF constructor overhead
 * on every process launch) while preserving full 1:1 GnuTLS 3.x TLS, X.509, and CSPRNG support.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <time.h>

/* GNUTLS_E_UNIMPLEMENTED_FEATURE (-50) / GNUTLS_E_INTERNAL_ERROR (-50) fallback when libgnutls is unavailable. */
#define BM_GNUTLS_E_UNIMPLEMENTED (-50)

typedef int (*fn_gnutls_rnd)(int level, void *data, size_t len);
typedef int (*fn_gnutls_global_init)(void);
typedef const char *(*fn_gnutls_ext_get_name)(unsigned int ext);
typedef int (*fn_gnutls_error_is_fatal)(int error);
typedef const char *(*fn_gnutls_strerror)(int error);

typedef int (*fn_gnutls_certificate_allocate_credentials)(void **res);
typedef void (*fn_gnutls_certificate_free_credentials)(void *sc);
typedef void (*fn_gnutls_certificate_set_verify_flags)(void *res, unsigned int flags);
typedef int (*fn_gnutls_certificate_set_x509_system_trust)(void *cred);
typedef int (*fn_gnutls_certificate_set_x509_trust_file)(void *cred, const char *cafile, int type);
typedef int (*fn_gnutls_certificate_set_x509_crl_file)(void *res, const char *crlfile, int type);
typedef int (*fn_gnutls_certificate_set_x509_key_file)(void *res, const char *certfile, const char *keyfile, int type);
typedef int (*fn_gnutls_certificate_set_x509_key_file2)(void *res, const char *certfile, const char *keyfile, int type, const char *pass, unsigned int flags);

typedef int (*fn_gnutls_anon_allocate_client_credentials)(void **sc);
typedef void (*fn_gnutls_anon_free_client_credentials)(void *sc);
typedef int (*fn_gnutls_anon_allocate_server_credentials)(void **sc);
typedef void (*fn_gnutls_anon_free_server_credentials)(void *sc);

typedef int (*fn_gnutls_init)(void **session, unsigned int flags);
typedef void (*fn_gnutls_deinit)(void *session);
typedef int (*fn_gnutls_priority_set_direct)(void *session, const char *priorities, const char **err_pos);
typedef void (*fn_gnutls_dh_set_prime_bits)(void *session, unsigned int bits);
typedef int (*fn_gnutls_dh_get_prime_bits)(void *session);
typedef int (*fn_gnutls_credentials_set)(void *session, int type, void *cred);
typedef int (*fn_gnutls_server_name_set)(void *session, int type, const void *name, size_t name_length);
typedef void (*fn_gnutls_transport_set_int2)(void *session, int r, int s);
typedef int (*fn_gnutls_handshake)(void *session);
typedef int (*fn_gnutls_bye)(void *session, int how);

typedef int (*fn_gnutls_certificate_verify_peers2)(void *session, unsigned int *status);
typedef int (*fn_gnutls_certificate_verify_peers3)(void *session, const char *hostname, unsigned int *status);
typedef int (*fn_gnutls_certificate_type_get)(void *session);
typedef const void *(*fn_gnutls_certificate_get_peers)(void *session, unsigned int *list_size);

typedef int (*fn_gnutls_x509_crt_init)(void **cert);
typedef void (*fn_gnutls_x509_crt_deinit)(void *cert);
typedef int (*fn_gnutls_x509_crt_import)(void *cert, const void *data, int format);
typedef unsigned int (*fn_gnutls_x509_crt_check_hostname)(void *cert, const char *hostname);
typedef unsigned int (*fn_gnutls_x509_crt_check_issuer)(void *cert, void *issuer);
typedef int (*fn_gnutls_x509_crt_export)(void *cert, int format, void *output_data, size_t *output_data_size);
typedef int (*fn_gnutls_x509_crt_get_version)(void *cert);
typedef int (*fn_gnutls_x509_crt_get_serial)(void *cert, void *result, size_t *result_size);
typedef int (*fn_gnutls_x509_crt_get_issuer_dn)(void *cert, char *buf, size_t *buf_size);
typedef int (*fn_gnutls_x509_crt_get_dn)(void *cert, char *buf, size_t *buf_size);
typedef time_t (*fn_gnutls_x509_crt_get_activation_time)(void *cert);
typedef time_t (*fn_gnutls_x509_crt_get_expiration_time)(void *cert);
typedef int (*fn_gnutls_x509_crt_get_pk_algorithm)(void *cert, unsigned int *bits);
typedef const char *(*fn_gnutls_pk_algorithm_get_name)(int algorithm);
typedef int (*fn_gnutls_pk_bits_to_sec_param)(int algo, unsigned int bits);
typedef const char *(*fn_gnutls_sec_param_get_name)(int param);
typedef int (*fn_gnutls_x509_crt_get_issuer_unique_id)(void *crt, char *buf, size_t *buf_size);
typedef int (*fn_gnutls_x509_crt_get_subject_unique_id)(void *crt, char *buf, size_t *buf_size);
typedef int (*fn_gnutls_x509_crt_get_signature_algorithm)(void *cert);
typedef const char *(*fn_gnutls_sign_get_name)(int algorithm);
typedef int (*fn_gnutls_x509_crt_get_key_id)(void *crt, unsigned int flags, unsigned char *output_data, size_t *output_data_size);
typedef int (*fn_gnutls_x509_crt_get_fingerprint)(void *cert, int algo, void *buf, size_t *buf_size);

typedef int (*fn_gnutls_kx_get)(void *session);
typedef const char *(*fn_gnutls_kx_get_name)(int algorithm);
typedef int (*fn_gnutls_protocol_get_version)(void *session);
typedef const char *(*fn_gnutls_protocol_get_name)(int version);
typedef int (*fn_gnutls_cipher_get)(void *session);
typedef const char *(*fn_gnutls_cipher_get_name)(int algorithm);
typedef int (*fn_gnutls_mac_get)(void *session);
typedef const char *(*fn_gnutls_mac_get_name)(int algorithm);
typedef unsigned int (*fn_gnutls_session_etm_status)(void *session);
typedef unsigned int (*fn_gnutls_safe_renegotiation_status)(void *session);

typedef intptr_t (*fn_gnutls_record_send)(void *session, const void *data, size_t data_size);
typedef intptr_t (*fn_gnutls_record_recv)(void *session, void *data, size_t data_size);
typedef size_t (*fn_gnutls_record_check_pending)(void *session);
typedef int (*fn_gnutls_record_get_direction)(void *session);

static pthread_once_t G_once = PTHREAD_ONCE_INIT;

static struct {
    int ok;
    void *dl;

    fn_gnutls_rnd rnd;
    fn_gnutls_global_init global_init;
    fn_gnutls_ext_get_name ext_get_name;
    fn_gnutls_error_is_fatal error_is_fatal;
    fn_gnutls_strerror strerror_fn;

    fn_gnutls_certificate_allocate_credentials certificate_allocate_credentials;
    fn_gnutls_certificate_free_credentials certificate_free_credentials;
    fn_gnutls_certificate_set_verify_flags certificate_set_verify_flags;
    fn_gnutls_certificate_set_x509_system_trust certificate_set_x509_system_trust;
    fn_gnutls_certificate_set_x509_trust_file certificate_set_x509_trust_file;
    fn_gnutls_certificate_set_x509_crl_file certificate_set_x509_crl_file;
    fn_gnutls_certificate_set_x509_key_file certificate_set_x509_key_file;
    fn_gnutls_certificate_set_x509_key_file2 certificate_set_x509_key_file2;

    fn_gnutls_anon_allocate_client_credentials anon_allocate_client_credentials;
    fn_gnutls_anon_free_client_credentials anon_free_client_credentials;
    fn_gnutls_anon_allocate_server_credentials anon_allocate_server_credentials;
    fn_gnutls_anon_free_server_credentials anon_free_server_credentials;

    fn_gnutls_init init;
    fn_gnutls_deinit deinit;
    fn_gnutls_priority_set_direct priority_set_direct;
    fn_gnutls_dh_set_prime_bits dh_set_prime_bits;
    fn_gnutls_dh_get_prime_bits dh_get_prime_bits;
    fn_gnutls_credentials_set credentials_set;
    fn_gnutls_server_name_set server_name_set;
    fn_gnutls_transport_set_int2 transport_set_int2;
    fn_gnutls_handshake handshake;
    fn_gnutls_bye bye;

    fn_gnutls_certificate_verify_peers2 certificate_verify_peers2;
    fn_gnutls_certificate_verify_peers3 certificate_verify_peers3;
    fn_gnutls_certificate_type_get certificate_type_get;
    fn_gnutls_certificate_get_peers certificate_get_peers;

    fn_gnutls_x509_crt_init x509_crt_init;
    fn_gnutls_x509_crt_deinit x509_crt_deinit;
    fn_gnutls_x509_crt_import x509_crt_import;
    fn_gnutls_x509_crt_check_hostname x509_crt_check_hostname;
    fn_gnutls_x509_crt_check_issuer x509_crt_check_issuer;
    fn_gnutls_x509_crt_export x509_crt_export;
    fn_gnutls_x509_crt_get_version x509_crt_get_version;
    fn_gnutls_x509_crt_get_serial x509_crt_get_serial;
    fn_gnutls_x509_crt_get_issuer_dn x509_crt_get_issuer_dn;
    fn_gnutls_x509_crt_get_dn x509_crt_get_dn;
    fn_gnutls_x509_crt_get_activation_time x509_crt_get_activation_time;
    fn_gnutls_x509_crt_get_expiration_time x509_crt_get_expiration_time;
    fn_gnutls_x509_crt_get_pk_algorithm x509_crt_get_pk_algorithm;
    fn_gnutls_pk_algorithm_get_name pk_algorithm_get_name;
    fn_gnutls_pk_bits_to_sec_param pk_bits_to_sec_param;
    fn_gnutls_sec_param_get_name sec_param_get_name;
    fn_gnutls_x509_crt_get_issuer_unique_id x509_crt_get_issuer_unique_id;
    fn_gnutls_x509_crt_get_subject_unique_id x509_crt_get_subject_unique_id;
    fn_gnutls_x509_crt_get_signature_algorithm x509_crt_get_signature_algorithm;
    fn_gnutls_sign_get_name sign_get_name;
    fn_gnutls_x509_crt_get_key_id x509_crt_get_key_id;
    fn_gnutls_x509_crt_get_fingerprint x509_crt_get_fingerprint;

    fn_gnutls_kx_get kx_get;
    fn_gnutls_kx_get_name kx_get_name;
    fn_gnutls_protocol_get_version protocol_get_version;
    fn_gnutls_protocol_get_name protocol_get_name;
    fn_gnutls_cipher_get cipher_get;
    fn_gnutls_cipher_get_name cipher_get_name;
    fn_gnutls_mac_get mac_get;
    fn_gnutls_mac_get_name mac_get_name;
    fn_gnutls_session_etm_status session_etm_status;
    fn_gnutls_safe_renegotiation_status safe_renegotiation_status;

    fn_gnutls_record_send record_send;
    fn_gnutls_record_recv record_recv;
    fn_gnutls_record_check_pending record_check_pending;
    fn_gnutls_record_get_direction record_get_direction;
} G;

static void ensure_gnutls_once(void) {
    G.dl = dlopen("libgnutls.so.30", RTLD_LAZY | RTLD_LOCAL);
    if (!G.dl) G.dl = dlopen("libgnutls.so", RTLD_LAZY | RTLD_LOCAL);
    if (!G.dl) G.dl = dlopen("libgnutls.30.dylib", RTLD_LAZY | RTLD_LOCAL);
    if (!G.dl) G.dl = dlopen("libgnutls.dylib", RTLD_LAZY | RTLD_LOCAL);
    if (!G.dl) return;

#define LOAD_GSYM(field, ty, name) do { G.field = (ty)dlsym(G.dl, name); } while (0)
    LOAD_GSYM(rnd, fn_gnutls_rnd, "gnutls_rnd");
    LOAD_GSYM(global_init, fn_gnutls_global_init, "gnutls_global_init");
    LOAD_GSYM(ext_get_name, fn_gnutls_ext_get_name, "gnutls_ext_get_name");
    LOAD_GSYM(error_is_fatal, fn_gnutls_error_is_fatal, "gnutls_error_is_fatal");
    LOAD_GSYM(strerror_fn, fn_gnutls_strerror, "gnutls_strerror");

    LOAD_GSYM(certificate_allocate_credentials, fn_gnutls_certificate_allocate_credentials, "gnutls_certificate_allocate_credentials");
    LOAD_GSYM(certificate_free_credentials, fn_gnutls_certificate_free_credentials, "gnutls_certificate_free_credentials");
    LOAD_GSYM(certificate_set_verify_flags, fn_gnutls_certificate_set_verify_flags, "gnutls_certificate_set_verify_flags");
    LOAD_GSYM(certificate_set_x509_system_trust, fn_gnutls_certificate_set_x509_system_trust, "gnutls_certificate_set_x509_system_trust");
    LOAD_GSYM(certificate_set_x509_trust_file, fn_gnutls_certificate_set_x509_trust_file, "gnutls_certificate_set_x509_trust_file");
    LOAD_GSYM(certificate_set_x509_crl_file, fn_gnutls_certificate_set_x509_crl_file, "gnutls_certificate_set_x509_crl_file");
    LOAD_GSYM(certificate_set_x509_key_file, fn_gnutls_certificate_set_x509_key_file, "gnutls_certificate_set_x509_key_file");
    LOAD_GSYM(certificate_set_x509_key_file2, fn_gnutls_certificate_set_x509_key_file2, "gnutls_certificate_set_x509_key_file2");

    LOAD_GSYM(anon_allocate_client_credentials, fn_gnutls_anon_allocate_client_credentials, "gnutls_anon_allocate_client_credentials");
    LOAD_GSYM(anon_free_client_credentials, fn_gnutls_anon_free_client_credentials, "gnutls_anon_free_client_credentials");
    LOAD_GSYM(anon_allocate_server_credentials, fn_gnutls_anon_allocate_server_credentials, "gnutls_anon_allocate_server_credentials");
    LOAD_GSYM(anon_free_server_credentials, fn_gnutls_anon_free_server_credentials, "gnutls_anon_free_server_credentials");

    LOAD_GSYM(init, fn_gnutls_init, "gnutls_init");
    LOAD_GSYM(deinit, fn_gnutls_deinit, "gnutls_deinit");
    LOAD_GSYM(priority_set_direct, fn_gnutls_priority_set_direct, "gnutls_priority_set_direct");
    LOAD_GSYM(dh_set_prime_bits, fn_gnutls_dh_set_prime_bits, "gnutls_dh_set_prime_bits");
    LOAD_GSYM(dh_get_prime_bits, fn_gnutls_dh_get_prime_bits, "gnutls_dh_get_prime_bits");
    LOAD_GSYM(credentials_set, fn_gnutls_credentials_set, "gnutls_credentials_set");
    LOAD_GSYM(server_name_set, fn_gnutls_server_name_set, "gnutls_server_name_set");
    LOAD_GSYM(transport_set_int2, fn_gnutls_transport_set_int2, "gnutls_transport_set_int2");
    LOAD_GSYM(handshake, fn_gnutls_handshake, "gnutls_handshake");
    LOAD_GSYM(bye, fn_gnutls_bye, "gnutls_bye");

    LOAD_GSYM(certificate_verify_peers2, fn_gnutls_certificate_verify_peers2, "gnutls_certificate_verify_peers2");
    LOAD_GSYM(certificate_verify_peers3, fn_gnutls_certificate_verify_peers3, "gnutls_certificate_verify_peers3");
    LOAD_GSYM(certificate_type_get, fn_gnutls_certificate_type_get, "gnutls_certificate_type_get");
    LOAD_GSYM(certificate_get_peers, fn_gnutls_certificate_get_peers, "gnutls_certificate_get_peers");

    LOAD_GSYM(x509_crt_init, fn_gnutls_x509_crt_init, "gnutls_x509_crt_init");
    LOAD_GSYM(x509_crt_deinit, fn_gnutls_x509_crt_deinit, "gnutls_x509_crt_deinit");
    LOAD_GSYM(x509_crt_import, fn_gnutls_x509_crt_import, "gnutls_x509_crt_import");
    LOAD_GSYM(x509_crt_check_hostname, fn_gnutls_x509_crt_check_hostname, "gnutls_x509_crt_check_hostname");
    LOAD_GSYM(x509_crt_check_issuer, fn_gnutls_x509_crt_check_issuer, "gnutls_x509_crt_check_issuer");
    LOAD_GSYM(x509_crt_export, fn_gnutls_x509_crt_export, "gnutls_x509_crt_export");
    LOAD_GSYM(x509_crt_get_version, fn_gnutls_x509_crt_get_version, "gnutls_x509_crt_get_version");
    LOAD_GSYM(x509_crt_get_serial, fn_gnutls_x509_crt_get_serial, "gnutls_x509_crt_get_serial");
    LOAD_GSYM(x509_crt_get_issuer_dn, fn_gnutls_x509_crt_get_issuer_dn, "gnutls_x509_crt_get_issuer_dn");
    LOAD_GSYM(x509_crt_get_dn, fn_gnutls_x509_crt_get_dn, "gnutls_x509_crt_get_dn");
    LOAD_GSYM(x509_crt_get_activation_time, fn_gnutls_x509_crt_get_activation_time, "gnutls_x509_crt_get_activation_time");
    LOAD_GSYM(x509_crt_get_expiration_time, fn_gnutls_x509_crt_get_expiration_time, "gnutls_x509_crt_get_expiration_time");
    LOAD_GSYM(x509_crt_get_pk_algorithm, fn_gnutls_x509_crt_get_pk_algorithm, "gnutls_x509_crt_get_pk_algorithm");
    LOAD_GSYM(pk_algorithm_get_name, fn_gnutls_pk_algorithm_get_name, "gnutls_pk_algorithm_get_name");
    LOAD_GSYM(pk_bits_to_sec_param, fn_gnutls_pk_bits_to_sec_param, "gnutls_pk_bits_to_sec_param");
    LOAD_GSYM(sec_param_get_name, fn_gnutls_sec_param_get_name, "gnutls_sec_param_get_name");
    LOAD_GSYM(x509_crt_get_issuer_unique_id, fn_gnutls_x509_crt_get_issuer_unique_id, "gnutls_x509_crt_get_issuer_unique_id");
    LOAD_GSYM(x509_crt_get_subject_unique_id, fn_gnutls_x509_crt_get_subject_unique_id, "gnutls_x509_crt_get_subject_unique_id");
    LOAD_GSYM(x509_crt_get_signature_algorithm, fn_gnutls_x509_crt_get_signature_algorithm, "gnutls_x509_crt_get_signature_algorithm");
    LOAD_GSYM(sign_get_name, fn_gnutls_sign_get_name, "gnutls_sign_get_name");
    LOAD_GSYM(x509_crt_get_key_id, fn_gnutls_x509_crt_get_key_id, "gnutls_x509_crt_get_key_id");
    LOAD_GSYM(x509_crt_get_fingerprint, fn_gnutls_x509_crt_get_fingerprint, "gnutls_x509_crt_get_fingerprint");

    LOAD_GSYM(kx_get, fn_gnutls_kx_get, "gnutls_kx_get");
    LOAD_GSYM(kx_get_name, fn_gnutls_kx_get_name, "gnutls_kx_get_name");
    LOAD_GSYM(protocol_get_version, fn_gnutls_protocol_get_version, "gnutls_protocol_get_version");
    LOAD_GSYM(protocol_get_name, fn_gnutls_protocol_get_name, "gnutls_protocol_get_name");
    LOAD_GSYM(cipher_get, fn_gnutls_cipher_get, "gnutls_cipher_get");
    LOAD_GSYM(cipher_get_name, fn_gnutls_cipher_get_name, "gnutls_cipher_get_name");
    LOAD_GSYM(mac_get, fn_gnutls_mac_get, "gnutls_mac_get");
    LOAD_GSYM(mac_get_name, fn_gnutls_mac_get_name, "gnutls_mac_get_name");
    LOAD_GSYM(session_etm_status, fn_gnutls_session_etm_status, "gnutls_session_etm_status");
    LOAD_GSYM(safe_renegotiation_status, fn_gnutls_safe_renegotiation_status, "gnutls_safe_renegotiation_status");

    LOAD_GSYM(record_send, fn_gnutls_record_send, "gnutls_record_send");
    LOAD_GSYM(record_recv, fn_gnutls_record_recv, "gnutls_record_recv");
    LOAD_GSYM(record_check_pending, fn_gnutls_record_check_pending, "gnutls_record_check_pending");
    LOAD_GSYM(record_get_direction, fn_gnutls_record_get_direction, "gnutls_record_get_direction");
#undef LOAD_GSYM

    G.ok = 1;
}

static int ensure_gnutls(void) {
    (void)pthread_once(&G_once, ensure_gnutls_once);
    return G.ok;
}

/* =========================================================================
 * Exported `bm_abi_gnutls_*` Thin Wrappers
 * ========================================================================= */

int32_t bm_abi_gnutls_rnd(int32_t level, uint8_t *data, uint64_t len) {
    if (!ensure_gnutls() || !G.rnd) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.rnd((int)level, (void *)data, (size_t)len);
}

int32_t bm_abi_gnutls_global_init(void) {
    if (!ensure_gnutls() || !G.global_init) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.global_init();
}

const char *bm_abi_gnutls_ext_get_name(uint32_t ext) {
    if (!ensure_gnutls() || !G.ext_get_name) return NULL;
    return G.ext_get_name((unsigned int)ext);
}

int32_t bm_abi_gnutls_error_is_fatal(int32_t err) {
    if (!ensure_gnutls() || !G.error_is_fatal) return err < 0 ? 1 : 0;
    return (int32_t)G.error_is_fatal((int)err);
}

const char *bm_abi_gnutls_strerror(int32_t err) {
    if (!ensure_gnutls() || !G.strerror_fn) return NULL;
    return G.strerror_fn((int)err);
}

int32_t bm_abi_gnutls_certificate_allocate_credentials(uint64_t *out_creds) {
    if (!ensure_gnutls() || !G.certificate_allocate_credentials) {
        if (out_creds) *out_creds = 0;
        return BM_GNUTLS_E_UNIMPLEMENTED;
    }
    void *creds = NULL;
    int rc = G.certificate_allocate_credentials(&creds);
    if (out_creds) *out_creds = (uint64_t)(uintptr_t)creds;
    return (int32_t)rc;
}

void bm_abi_gnutls_certificate_free_credentials(uint64_t creds) {
    if (!ensure_gnutls() || !G.certificate_free_credentials) return;
    G.certificate_free_credentials((void *)(uintptr_t)creds);
}

void bm_abi_gnutls_certificate_set_verify_flags(uint64_t creds, uint32_t flags) {
    if (!ensure_gnutls() || !G.certificate_set_verify_flags) return;
    G.certificate_set_verify_flags((void *)(uintptr_t)creds, (unsigned int)flags);
}

int32_t bm_abi_gnutls_certificate_set_x509_system_trust(uint64_t creds) {
    if (!ensure_gnutls() || !G.certificate_set_x509_system_trust) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.certificate_set_x509_system_trust((void *)(uintptr_t)creds);
}

int32_t bm_abi_gnutls_certificate_set_x509_trust_file(uint64_t creds, const char *cafile, int32_t fmt) {
    if (!ensure_gnutls() || !G.certificate_set_x509_trust_file) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.certificate_set_x509_trust_file((void *)(uintptr_t)creds, cafile, (int)fmt);
}

int32_t bm_abi_gnutls_certificate_set_x509_crl_file(uint64_t creds, const char *crlfile, int32_t fmt) {
    if (!ensure_gnutls() || !G.certificate_set_x509_crl_file) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.certificate_set_x509_crl_file((void *)(uintptr_t)creds, crlfile, (int)fmt);
}

int32_t bm_abi_gnutls_certificate_set_x509_key_file(uint64_t creds, const char *certfile, const char *keyfile, int32_t fmt) {
    if (!ensure_gnutls() || !G.certificate_set_x509_key_file) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.certificate_set_x509_key_file((void *)(uintptr_t)creds, certfile, keyfile, (int)fmt);
}

int32_t bm_abi_gnutls_certificate_set_x509_key_file2(uint64_t creds, const char *certfile, const char *keyfile, int32_t fmt, const char *pass, uint32_t flags) {
    if (!ensure_gnutls() || !G.certificate_set_x509_key_file2) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.certificate_set_x509_key_file2((void *)(uintptr_t)creds, certfile, keyfile, (int)fmt, pass, (unsigned int)flags);
}

int32_t bm_abi_gnutls_anon_allocate_client_credentials(uint64_t *out_creds) {
    if (!ensure_gnutls() || !G.anon_allocate_client_credentials) {
        if (out_creds) *out_creds = 0;
        return BM_GNUTLS_E_UNIMPLEMENTED;
    }
    void *creds = NULL;
    int rc = G.anon_allocate_client_credentials(&creds);
    if (out_creds) *out_creds = (uint64_t)(uintptr_t)creds;
    return (int32_t)rc;
}

void bm_abi_gnutls_anon_free_client_credentials(uint64_t creds) {
    if (!ensure_gnutls() || !G.anon_free_client_credentials) return;
    G.anon_free_client_credentials((void *)(uintptr_t)creds);
}

int32_t bm_abi_gnutls_anon_allocate_server_credentials(uint64_t *out_creds) {
    if (!ensure_gnutls() || !G.anon_allocate_server_credentials) {
        if (out_creds) *out_creds = 0;
        return BM_GNUTLS_E_UNIMPLEMENTED;
    }
    void *creds = NULL;
    int rc = G.anon_allocate_server_credentials(&creds);
    if (out_creds) *out_creds = (uint64_t)(uintptr_t)creds;
    return (int32_t)rc;
}

void bm_abi_gnutls_anon_free_server_credentials(uint64_t creds) {
    if (!ensure_gnutls() || !G.anon_free_server_credentials) return;
    G.anon_free_server_credentials((void *)(uintptr_t)creds);
}

int32_t bm_abi_gnutls_init(uint64_t *out_session, uint32_t flags) {
    if (!ensure_gnutls() || !G.init) {
        if (out_session) *out_session = 0;
        return BM_GNUTLS_E_UNIMPLEMENTED;
    }
    void *sess = NULL;
    int rc = G.init(&sess, (unsigned int)flags);
    if (out_session) *out_session = (uint64_t)(uintptr_t)sess;
    return (int32_t)rc;
}

void bm_abi_gnutls_deinit(uint64_t session) {
    if (!ensure_gnutls() || !G.deinit) return;
    G.deinit((void *)(uintptr_t)session);
}

int32_t bm_abi_gnutls_priority_set_direct(uint64_t session, const char *priorities, uint64_t *err_pos) {
    if (!ensure_gnutls() || !G.priority_set_direct) {
        if (err_pos) *err_pos = 0;
        return BM_GNUTLS_E_UNIMPLEMENTED;
    }
    const char *ep = NULL;
    int rc = G.priority_set_direct((void *)(uintptr_t)session, priorities, err_pos ? &ep : NULL);
    if (err_pos) *err_pos = (uint64_t)(uintptr_t)ep;
    return (int32_t)rc;
}

void bm_abi_gnutls_dh_set_prime_bits(uint64_t session, uint32_t bits) {
    if (!ensure_gnutls() || !G.dh_set_prime_bits) return;
    G.dh_set_prime_bits((void *)(uintptr_t)session, (unsigned int)bits);
}

int32_t bm_abi_gnutls_dh_get_prime_bits(uint64_t session) {
    if (!ensure_gnutls() || !G.dh_get_prime_bits) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.dh_get_prime_bits((void *)(uintptr_t)session);
}

int32_t bm_abi_gnutls_credentials_set(uint64_t session, int32_t cred_type, uint64_t creds) {
    if (!ensure_gnutls() || !G.credentials_set) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.credentials_set((void *)(uintptr_t)session, (int)cred_type, (void *)(uintptr_t)creds);
}

int32_t bm_abi_gnutls_server_name_set(uint64_t session, int32_t name_type, const uint8_t *name, uint64_t name_len) {
    if (!ensure_gnutls() || !G.server_name_set) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.server_name_set((void *)(uintptr_t)session, (int)name_type, (const void *)name, (size_t)name_len);
}

void bm_abi_gnutls_transport_set_int2(uint64_t session, int32_t recv_fd, int32_t send_fd) {
    if (!ensure_gnutls() || !G.transport_set_int2) return;
    G.transport_set_int2((void *)(uintptr_t)session, (int)recv_fd, (int)send_fd);
}

int32_t bm_abi_gnutls_handshake(uint64_t session) {
    if (!ensure_gnutls() || !G.handshake) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.handshake((void *)(uintptr_t)session);
}

int32_t bm_abi_gnutls_bye(uint64_t session, int32_t how) {
    if (!ensure_gnutls() || !G.bye) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.bye((void *)(uintptr_t)session, (int)how);
}

int32_t bm_abi_gnutls_certificate_verify_peers2(uint64_t session, uint32_t *status) {
    if (!ensure_gnutls() || !G.certificate_verify_peers2) {
        if (status) *status = 0;
        return BM_GNUTLS_E_UNIMPLEMENTED;
    }
    unsigned int st = status ? (unsigned int)*status : 0;
    int rc = G.certificate_verify_peers2((void *)(uintptr_t)session, status ? &st : NULL);
    if (status) *status = (uint32_t)st;
    return (int32_t)rc;
}

int32_t bm_abi_gnutls_certificate_verify_peers3(uint64_t session, const char *hostname, uint32_t *status) {
    if (!ensure_gnutls() || !G.certificate_verify_peers3) {
        if (status) *status = 0;
        return BM_GNUTLS_E_UNIMPLEMENTED;
    }
    unsigned int st = status ? (unsigned int)*status : 0;
    int rc = G.certificate_verify_peers3((void *)(uintptr_t)session, hostname, status ? &st : NULL);
    if (status) *status = (uint32_t)st;
    return (int32_t)rc;
}

int32_t bm_abi_gnutls_certificate_type_get(uint64_t session) {
    if (!ensure_gnutls() || !G.certificate_type_get) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.certificate_type_get((void *)(uintptr_t)session);
}

const void *bm_abi_gnutls_certificate_get_peers(uint64_t session, uint32_t *list_size) {
    if (!ensure_gnutls() || !G.certificate_get_peers) {
        if (list_size) *list_size = 0;
        return NULL;
    }
    unsigned int sz = list_size ? (unsigned int)*list_size : 0;
    const void *res = G.certificate_get_peers((void *)(uintptr_t)session, list_size ? &sz : NULL);
    if (list_size) *list_size = (uint32_t)sz;
    return res;
}

int32_t bm_abi_gnutls_x509_crt_init(uint64_t *out_cert) {
    if (!ensure_gnutls() || !G.x509_crt_init) {
        if (out_cert) *out_cert = 0;
        return BM_GNUTLS_E_UNIMPLEMENTED;
    }
    void *cert = NULL;
    int rc = G.x509_crt_init(&cert);
    if (out_cert) *out_cert = (uint64_t)(uintptr_t)cert;
    return (int32_t)rc;
}

void bm_abi_gnutls_x509_crt_deinit(uint64_t cert) {
    if (!ensure_gnutls() || !G.x509_crt_deinit) return;
    G.x509_crt_deinit((void *)(uintptr_t)cert);
}

int32_t bm_abi_gnutls_x509_crt_import(uint64_t cert, uint64_t datum_ptr, int32_t fmt) {
    if (!ensure_gnutls() || !G.x509_crt_import) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.x509_crt_import((void *)(uintptr_t)cert, (const void *)(uintptr_t)datum_ptr, (int)fmt);
}

uint32_t bm_abi_gnutls_x509_crt_check_hostname(uint64_t cert, const char *hostname) {
    if (!ensure_gnutls() || !G.x509_crt_check_hostname) return 0u;
    return (uint32_t)G.x509_crt_check_hostname((void *)(uintptr_t)cert, hostname);
}

uint32_t bm_abi_gnutls_x509_crt_check_issuer(uint64_t cert, uint64_t issuer) {
    if (!ensure_gnutls() || !G.x509_crt_check_issuer) return 0u;
    return (uint32_t)G.x509_crt_check_issuer((void *)(uintptr_t)cert, (void *)(uintptr_t)issuer);
}

int32_t bm_abi_gnutls_x509_crt_export(uint64_t cert, int32_t fmt, uint8_t *out, uint64_t *out_size) {
    if (!ensure_gnutls() || !G.x509_crt_export) return BM_GNUTLS_E_UNIMPLEMENTED;
    size_t sz = out_size ? (size_t)*out_size : 0;
    int rc = G.x509_crt_export((void *)(uintptr_t)cert, (int)fmt, (void *)out, out_size ? &sz : NULL);
    if (out_size) *out_size = (uint64_t)sz;
    return (int32_t)rc;
}

int32_t bm_abi_gnutls_x509_crt_get_version(uint64_t cert) {
    if (!ensure_gnutls() || !G.x509_crt_get_version) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.x509_crt_get_version((void *)(uintptr_t)cert);
}

int32_t bm_abi_gnutls_x509_crt_get_serial(uint64_t cert, uint8_t *out, uint64_t *out_size) {
    if (!ensure_gnutls() || !G.x509_crt_get_serial) return BM_GNUTLS_E_UNIMPLEMENTED;
    size_t sz = out_size ? (size_t)*out_size : 0;
    int rc = G.x509_crt_get_serial((void *)(uintptr_t)cert, (void *)out, out_size ? &sz : NULL);
    if (out_size) *out_size = (uint64_t)sz;
    return (int32_t)rc;
}

int32_t bm_abi_gnutls_x509_crt_get_issuer_dn(uint64_t cert, char *out, uint64_t *out_size) {
    if (!ensure_gnutls() || !G.x509_crt_get_issuer_dn) return BM_GNUTLS_E_UNIMPLEMENTED;
    size_t sz = out_size ? (size_t)*out_size : 0;
    int rc = G.x509_crt_get_issuer_dn((void *)(uintptr_t)cert, out, out_size ? &sz : NULL);
    if (out_size) *out_size = (uint64_t)sz;
    return (int32_t)rc;
}

int32_t bm_abi_gnutls_x509_crt_get_dn(uint64_t cert, char *out, uint64_t *out_size) {
    if (!ensure_gnutls() || !G.x509_crt_get_dn) return BM_GNUTLS_E_UNIMPLEMENTED;
    size_t sz = out_size ? (size_t)*out_size : 0;
    int rc = G.x509_crt_get_dn((void *)(uintptr_t)cert, out, out_size ? &sz : NULL);
    if (out_size) *out_size = (uint64_t)sz;
    return (int32_t)rc;
}

int64_t bm_abi_gnutls_x509_crt_get_activation_time(uint64_t cert) {
    if (!ensure_gnutls() || !G.x509_crt_get_activation_time) return (int64_t)-1;
    return (int64_t)G.x509_crt_get_activation_time((void *)(uintptr_t)cert);
}

int64_t bm_abi_gnutls_x509_crt_get_expiration_time(uint64_t cert) {
    if (!ensure_gnutls() || !G.x509_crt_get_expiration_time) return (int64_t)-1;
    return (int64_t)G.x509_crt_get_expiration_time((void *)(uintptr_t)cert);
}

int32_t bm_abi_gnutls_x509_crt_get_pk_algorithm(uint64_t cert, uint32_t *out_bits) {
    if (!ensure_gnutls() || !G.x509_crt_get_pk_algorithm) {
        if (out_bits) *out_bits = 0;
        return BM_GNUTLS_E_UNIMPLEMENTED;
    }
    unsigned int bits = out_bits ? (unsigned int)*out_bits : 0;
    int rc = G.x509_crt_get_pk_algorithm((void *)(uintptr_t)cert, out_bits ? &bits : NULL);
    if (out_bits) *out_bits = (uint32_t)bits;
    return (int32_t)rc;
}

const char *bm_abi_gnutls_pk_algorithm_get_name(int32_t algo) {
    if (!ensure_gnutls() || !G.pk_algorithm_get_name) return NULL;
    return G.pk_algorithm_get_name((int)algo);
}

int32_t bm_abi_gnutls_pk_bits_to_sec_param(int32_t algo, uint32_t bits) {
    if (!ensure_gnutls() || !G.pk_bits_to_sec_param) return 0;
    return (int32_t)G.pk_bits_to_sec_param((int)algo, (unsigned int)bits);
}

const char *bm_abi_gnutls_sec_param_get_name(int32_t param) {
    if (!ensure_gnutls() || !G.sec_param_get_name) return NULL;
    return G.sec_param_get_name((int)param);
}

int32_t bm_abi_gnutls_x509_crt_get_issuer_unique_id(uint64_t cert, char *out, uint64_t *out_size) {
    if (!ensure_gnutls() || !G.x509_crt_get_issuer_unique_id) return BM_GNUTLS_E_UNIMPLEMENTED;
    size_t sz = out_size ? (size_t)*out_size : 0;
    int rc = G.x509_crt_get_issuer_unique_id((void *)(uintptr_t)cert, out, out_size ? &sz : NULL);
    if (out_size) *out_size = (uint64_t)sz;
    return (int32_t)rc;
}

int32_t bm_abi_gnutls_x509_crt_get_subject_unique_id(uint64_t cert, char *out, uint64_t *out_size) {
    if (!ensure_gnutls() || !G.x509_crt_get_subject_unique_id) return BM_GNUTLS_E_UNIMPLEMENTED;
    size_t sz = out_size ? (size_t)*out_size : 0;
    int rc = G.x509_crt_get_subject_unique_id((void *)(uintptr_t)cert, out, out_size ? &sz : NULL);
    if (out_size) *out_size = (uint64_t)sz;
    return (int32_t)rc;
}

int32_t bm_abi_gnutls_x509_crt_get_signature_algorithm(uint64_t cert) {
    if (!ensure_gnutls() || !G.x509_crt_get_signature_algorithm) return BM_GNUTLS_E_UNIMPLEMENTED;
    return (int32_t)G.x509_crt_get_signature_algorithm((void *)(uintptr_t)cert);
}

const char *bm_abi_gnutls_sign_get_name(int32_t algo) {
    if (!ensure_gnutls() || !G.sign_get_name) return NULL;
    return G.sign_get_name((int)algo);
}

int32_t bm_abi_gnutls_x509_crt_get_key_id(uint64_t cert, uint32_t flags, uint8_t *out, uint64_t *out_size) {
    if (!ensure_gnutls() || !G.x509_crt_get_key_id) return BM_GNUTLS_E_UNIMPLEMENTED;
    size_t sz = out_size ? (size_t)*out_size : 0;
    int rc = G.x509_crt_get_key_id((void *)(uintptr_t)cert, (unsigned int)flags, (unsigned char *)out, out_size ? &sz : NULL);
    if (out_size) *out_size = (uint64_t)sz;
    return (int32_t)rc;
}

int32_t bm_abi_gnutls_x509_crt_get_fingerprint(uint64_t cert, int32_t algo, uint8_t *out, uint64_t *out_size) {
    if (!ensure_gnutls() || !G.x509_crt_get_fingerprint) return BM_GNUTLS_E_UNIMPLEMENTED;
    size_t sz = out_size ? (size_t)*out_size : 0;
    int rc = G.x509_crt_get_fingerprint((void *)(uintptr_t)cert, (int)algo, (void *)out, out_size ? &sz : NULL);
    if (out_size) *out_size = (uint64_t)sz;
    return (int32_t)rc;
}

int32_t bm_abi_gnutls_kx_get(uint64_t session) {
    if (!ensure_gnutls() || !G.kx_get) return 0;
    return (int32_t)G.kx_get((void *)(uintptr_t)session);
}

const char *bm_abi_gnutls_kx_get_name(int32_t algo) {
    if (!ensure_gnutls() || !G.kx_get_name) return NULL;
    return G.kx_get_name((int)algo);
}

int32_t bm_abi_gnutls_protocol_get_version(uint64_t session) {
    if (!ensure_gnutls() || !G.protocol_get_version) return 0;
    return (int32_t)G.protocol_get_version((void *)(uintptr_t)session);
}

const char *bm_abi_gnutls_protocol_get_name(int32_t proto) {
    if (!ensure_gnutls() || !G.protocol_get_name) return NULL;
    return G.protocol_get_name((int)proto);
}

int32_t bm_abi_gnutls_cipher_get(uint64_t session) {
    if (!ensure_gnutls() || !G.cipher_get) return 0;
    return (int32_t)G.cipher_get((void *)(uintptr_t)session);
}

const char *bm_abi_gnutls_cipher_get_name(int32_t algo) {
    if (!ensure_gnutls() || !G.cipher_get_name) return NULL;
    return G.cipher_get_name((int)algo);
}

int32_t bm_abi_gnutls_mac_get(uint64_t session) {
    if (!ensure_gnutls() || !G.mac_get) return 0;
    return (int32_t)G.mac_get((void *)(uintptr_t)session);
}

const char *bm_abi_gnutls_mac_get_name(int32_t algo) {
    if (!ensure_gnutls() || !G.mac_get_name) return NULL;
    return G.mac_get_name((int)algo);
}

uint32_t bm_abi_gnutls_session_etm_status(uint64_t session) {
    if (!ensure_gnutls() || !G.session_etm_status) return 0u;
    return (uint32_t)G.session_etm_status((void *)(uintptr_t)session);
}

uint32_t bm_abi_gnutls_safe_renegotiation_status(uint64_t session) {
    if (!ensure_gnutls() || !G.safe_renegotiation_status) return 0u;
    return (uint32_t)G.safe_renegotiation_status((void *)(uintptr_t)session);
}

int64_t bm_abi_gnutls_record_send(uint64_t session, const uint8_t *data, uint64_t data_size) {
    if (!ensure_gnutls() || !G.record_send) return (int64_t)BM_GNUTLS_E_UNIMPLEMENTED;
    return (int64_t)G.record_send((void *)(uintptr_t)session, (const void *)data, (size_t)data_size);
}

int64_t bm_abi_gnutls_record_recv(uint64_t session, uint8_t *data, uint64_t data_size) {
    if (!ensure_gnutls() || !G.record_recv) return (int64_t)BM_GNUTLS_E_UNIMPLEMENTED;
    return (int64_t)G.record_recv((void *)(uintptr_t)session, (void *)data, (size_t)data_size);
}

uint64_t bm_abi_gnutls_record_check_pending(uint64_t session) {
    if (!ensure_gnutls() || !G.record_check_pending) return 0u;
    return (uint64_t)G.record_check_pending((void *)(uintptr_t)session);
}

int32_t bm_abi_gnutls_record_get_direction(uint64_t session) {
    if (!ensure_gnutls() || !G.record_get_direction) return 0;
    return (int32_t)G.record_get_direction((void *)(uintptr_t)session);
}
