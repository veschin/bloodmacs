{
  lib,
  stdenv,
  clang,
  lld,
  gnutls,
  autoPatchelfHook,
  bubblewrap,
  blood,
  src,
}:
let
  ldso = stdenv.cc.bintools.dynamicLinker;
  libDir = stdenv.hostPlatform.libDir;
  interp = "/${libDir}/${baseNameOf ldso}";
in
stdenv.mkDerivation rec {
  pname = "bloodmacs";
  version = "0.1.0";
  inherit src;

  nativeBuildInputs = [
    bubblewrap
    blood
    clang
    lld
    autoPatchelfHook
  ];
  buildInputs = [
    gnutls
    stdenv.cc.cc.lib
  ];

  buildPhase = ''
    runHook preBuild

    # The upstream Blood compiler hashes its own ELF to verify std-store, so
    # it must run byte-identical (no patchelf). The Nix build sandbox has no
    # FHS loader, so bind-mount the toolchain's dynamic loader into a private
    # namespace for the compiler invocation only. Build flags follow AGENTS.md
    # resource discipline, with BLOOD_CPU=generic for a portable binary.
    ulimit -s 8192
    L=${ldso}
    nice -n 19 bwrap --unshare-all --share-net \
      --tmpfs / \
      --dir /${libDir} --ro-bind "$L" "${interp}" \
      --ro-bind /nix /nix \
      --bind "$PWD" "$PWD" \
      --chdir "$PWD" \
      --tmpfs /tmp --proc /proc --dev /dev \
      --setenv TMPDIR /tmp --setenv HOME /tmp --setenv XDG_CACHE_HOME /tmp/.cache \
      --setenv BLOOD_TOOLCHAIN local \
      --setenv BLOOD_OFFLINE 1 \
      --setenv BLOOD_CPU generic \
      --setenv BLOOD_JOBS 1 \
      --setenv BLOOD_THREADS 1 \
      --setenv BLOOD_CC "${clang}/bin/clang" \
      -- "${blood}/libexec/blood/blood" \
      --db .blood-db-nix build cli.main --opt 3 --lto thin -o bloodmacs

    runHook postBuild
  '';

  doCheck = true;
  checkPhase = ''
    runHook preCheck

    export LD_LIBRARY_PATH="${lib.makeLibraryPath buildInputs}"
    output="$(./bloodmacs -Q --batch --eval '(princ (+ 1 2))')"
    if [ "$output" != "3" ]; then
      echo "unexpected smoke test output: $output" >&2
      exit 1
    fi

    runHook postCheck
  '';

  installPhase = ''
    runHook preInstall

    install -Dm755 bloodmacs $out/bin/bloodmacs

    runHook postInstall
  '';

  meta = {
    description = "Native rewrite of GNU Emacs in Blood";
    homepage = "https://github.com/veschin/bloodmacs";
    mainProgram = "bloodmacs";
    platforms = [
      "x86_64-linux"
      "aarch64-linux"
    ];
  };
}
