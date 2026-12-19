lib: let
  numbered = prefix: colors:
    builtins.listToAttrs (lib.imap0 (i: lib.nameValuePair "${prefix}${toString i}") colors);
in
  with (import ./gruvbox-theme.nix).gruvbox-rgb;
    lib.generators.toINI {} {
      Flags.InputFieldsBackgroundColor = true;

      "Message Text Colors" = {
        TextViewBackground = bg0;
        AlternateBackground = bg1;
        ChannelMessage = fg1;
        QueryMessage = fg1;
        BacklogMessage = fg4;
        ServerMessage = bright_yellow;
        CommandMessage = bright_purple;
        ActionMessage = bright_aqua;
        Action = bright_aqua;
        Time = fg4;
        Hyperlink = bright_blue;
      };

      Appearance =
        numbered "IrcColorCode" (
          [fg0 bg0_h blue green bright_red red purple bright_orange]
          ++ [bright_yellow bright_green aqua bright_aqua bright_blue bright_purple gray fg3]
        )
        // numbered "NickColor" [bright_purple bright_blue bright_orange bright_green bright_aqua bright_yellow fg3 bright_red fg0];

      "Highlight List" = {
        HighlightNickColor = bright_red;
        HighlightOwnLinesColor = bright_yellow;
      };

      "Tab Notifications" = {
        TabNotificationsSystemColor = bright_blue;
        TabNotificationsMsgsColor = bright_green;
        TabNotificationsPrivateColor = bright_purple;
        TabNotificationsEventsColor = bright_aqua;
        TabNotificationsNickColor = bright_red;
        TabNotificationsHighlightsColor = bright_orange;
      };
    }
