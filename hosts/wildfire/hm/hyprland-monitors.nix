{
  lib,
  pkgs,
  ...
}: let
  scripts = import ../../../modules/scripts {inherit pkgs;};
in {
  wayland.windowManager.hyprland = {
    extraConfig = lib.mkAfter ''
      hl.on("hyprland.start", function()
        hl.exec_cmd("${scripts.desktop-power-profile}/bin/desktop-power-profile set powersave")
      end)
    '';

    settings.monitor = [
      {
        output = "DP-3";
        mode = "2560x1440@120.00";
        position = "auto-right";
        scale = "1";
        vrr = 0;
        cm = "srgb";
      }
      {
        output = "DP-1";
        mode = "2560x1440@120.00";
        position = "0x0";
        scale = "1";
        vrr = 0;
        cm = "srgb";
      }
    ];
  };
}
