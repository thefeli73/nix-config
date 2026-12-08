{pkgs, ...}: let
  colors = import ../gruvbox-theme.nix;
  rgba = color: "rgba(${colors.gruvbox-rgb.${color}},1.0)";
in {
  wayland.windowManager.hyprland = {
    enable = true;
    configType = "lua";
    systemd.enable = false;
    extraLuaFiles.desktop = ./hyprland.lua;
    settings.config.general.col = {
      active_border = {
        colors = map rgba ["fg0" "bg4" "bg2"];
        angle = 30;
      };
      inactive_border = rgba "bg2";
    };

    extraConfig = ''
      hl.on("hyprland.start", function()
        hl.exec_cmd("${pkgs.solaar}/bin/solaar --window hide")
      end)
    '';
  };

  systemd.user.services.stretchly = {
    Unit = {
      Description = "Stretchly break reminder";
      After = ["graphical-session.target" "waybar.service"];
      Wants = ["waybar.service"];
      PartOf = ["graphical-session.target"];
    };

    Service = {
      ExecStartPre = "${pkgs.coreutils}/bin/sleep 10";
      ExecStart = "${pkgs.stretchly}/bin/stretchly";
      Restart = "on-failure";
      RestartSec = 5;
    };

    Install.WantedBy = ["graphical-session.target"];
  };
}
