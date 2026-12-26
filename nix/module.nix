{ self }:
{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.programs.bloodmacs;
in
{
  options.programs.bloodmacs = {
    enable = lib.mkEnableOption "Bloodmacs, a native rewrite of GNU Emacs in Blood";

    package = lib.mkOption {
      type = lib.types.package;
      default = self.packages.${pkgs.stdenv.hostPlatform.system}.default;
      defaultText = lib.literalExpression "inputs.bloodmacs.packages.\${pkgs.system}.default";
      description = "The Bloodmacs package to install.";
    };
  };

  config = lib.mkIf cfg.enable {
    environment.systemPackages = [ cfg.package ];
  };
}
