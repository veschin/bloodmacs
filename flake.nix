{
  description = "Bloodmacs — a native rewrite of GNU Emacs in Blood";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f system nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAllSystems (
        system: pkgs: rec {
          blood = pkgs.callPackage ./nix/blood.nix { };
          bloodmacs = pkgs.callPackage ./nix/bloodmacs.nix {
            inherit blood;
            src = self;
          };
          default = bloodmacs;
        }
      );

      apps = forAllSystems (
        system: pkgs: rec {
          bloodmacs = {
            type = "app";
            program = "${self.packages.${system}.bloodmacs}/bin/bloodmacs";
            meta.description = "Run Bloodmacs";
          };
          default = bloodmacs;
        }
      );

      overlays.default = final: prev: {
        blood = final.callPackage ./nix/blood.nix { };
        bloodmacs = final.callPackage ./nix/bloodmacs.nix {
          blood = final.blood;
          src = self;
        };
      };

      nixosModules.bloodmacs = import ./nix/module.nix { inherit self; };
      nixosModules.default = self.nixosModules.bloodmacs;

      devShells = forAllSystems (
        system: pkgs:
        let
          blood = pkgs.callPackage ./nix/blood.nix { };
        in
        {
          default = pkgs.mkShell {
            packages = [
              blood
              pkgs.clang
              pkgs.lld
              pkgs.gnutls
            ];
            BLOOD_TOOLCHAIN = "local";
            BLOOD_CC = "${pkgs.clang}/bin/clang";
          };
        }
      );

      formatter = forAllSystems (_system: pkgs: pkgs.nixfmt);
    };
}
