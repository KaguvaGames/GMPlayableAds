var _t = global.gtest;
draw_set_font(fnt_demo);
draw_set_halign(fa_left);
draw_set_valign(fa_top);
draw_text_transformed(20, 20, "GMPlayableAds self-test\n" + string(_t.passed) + " passed, " + string(_t.failed) + " failed" + (_t.over ? "\nRESULT=" + (_t.failed == 0 ? "PASS" : "FAIL") : ""), 0.5, 0.5, 0);
