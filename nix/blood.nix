{
  lib,
  stdenv,
  fetchurl,
}:
let
  sources = {
    x86_64-linux = {
      arch = "x86_64";
      hash = "sha256-8hiUUldZZ/ANdU6KnGfcapFfnY6BELZVFNz1JUfiC3s=";
    };
    aarch64-linux = {
      arch = "arm64";
      hash = "sha256-KkART/E3CX6jkQNR+IWXYnEq9WfV1Dh8z5LtFQcdpGg=";
    };
  };
  source =
    sources.${stdenv.hostPlatform.system}
      or (throw "blood toolchain: unsupported system ${stdenv.hostPlatform.system}");
in
stdenv.mkDerivation rec {
  pname = "blood";
  version = "0.0.22";

  src = fetchurl {
    url = "https://github.com/anomalyco/blood/releases/download/v${version}/blood-${version}-linux-${source.arch}.tar.gz";
    inherit (source) hash;
  };

  sourceRoot = ".";

  # Blood hashes its own ELF bytes to identify std-store/sysroot.k2, so the
  # compiler binary must not be patched or stripped.
  dontBuild = true;
  dontStrip = true;
  dontPatchELF = true;

  installPhase = ''
    runHook preInstall

    mkdir -p $out/libexec/blood $out/bin
    cp -r . $out/libexec/blood/
    ln -s $out/libexec/blood/blood $out/bin/blood
    ln -s $out/libexec/blood/blood-dev $out/bin/blood-dev

    runHook postInstall
  '';

  meta = {
    description = "Blood programming language compiler and toolchain";
    homepage = "https://github.com/anomalyco/blood";
    license = lib.licenses.mit;
    mainProgram = "blood";
    platforms = builtins.attrNames sources;
  };
}
