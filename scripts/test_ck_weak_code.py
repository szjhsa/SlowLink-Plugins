import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILTIN = ROOT / "plugins" / "builtin"
RULES = json.loads((BUILTIN / "rules.json").read_text(encoding="utf-8-sig"))
# 线上“CK 完整码”触发规则的等价形式：CK 后恰好 12 个非空白字符。
LIVE_CK_RULE = r"(?<![A-Za-z0-9])CK[^\s]{12}(?=$|\s|[，。！？？；：、】]|[,.;:)\]}<>`~*](?![A-Za-z0-9_-]))"

MESSAGE_81324 = (
    "是的，该 Wiki 页面提到了可以通过庄达菲 bot 上传资源。\n\n"
    "关于您提到的“独享车长”能否上传链接资源，具体规则如下：\n"
    "车长可以自助通过庄达菲 bot 上传 115 分享链接。\n\n"
    "如果您需要获取 cookie 或查看更详细的教程，也可以参考 Wiki 页面或扫码访问 ck.wenjian.de。\n\n"
    "━━━━━━━━━━━━━━━\n"
    "[问题摘要]: https://wiki.wenjian.de/zh/driver 这里面有写没"
)


def load_hooks():
    loaded = {}

    def load_plugin_module(name):
        key = f"ckcheck_{name}"
        if key not in sys.modules:
            spec = importlib.util.spec_from_file_location(key, BUILTIN / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            assert spec is not None and spec.loader is not None
            sys.modules[key] = module
            spec.loader.exec_module(module)
        loaded[name] = sys.modules[key]
        return loaded[name]

    fake_runtime = types.ModuleType("plugin_runtime")
    fake_runtime.load_plugin_module = load_plugin_module
    fake_runtime.active_plugin_id = lambda: "builtin"
    fake_runtime.call_hook = lambda *a, **k: None
    sys.modules["plugin_runtime"] = fake_runtime
    spec = importlib.util.spec_from_file_location("ckcheck_hooks", BUILTIN / "hooks.py")
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


class CkWeakCodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import re

        cls.hooks = load_hooks()
        cls.live_rule = re.compile(LIVE_CK_RULE, re.I)

    def match(self, text):
        payload = {
            "text": text,
            "normalized": text,
            "compact": text,
            "format_gates": RULES.get("format_gates") or {},
            "config": RULES.get("matcher") or {},
            "rule_policy": {"rule_type": "code"},
        }
        return self.hooks.match_plugin_event(payload)

    def test_domain_with_trailing_punctuation_is_suppressed(self):
        for text in (
            MESSAGE_81324,
            "扫码访问 ck.wenjian.de。",
            "扫码访问 ck.wenjian.de,",
            "扫码访问 ck.wenjian.de/",
        ):
            with self.subTest(text=text[:24]):
                self.assertTrue(
                    self.live_rule.search(text),
                    msg="样例应当被线上 CK 规则命中，否则这个用例没有意义",
                )
                result = self.match(text)
                self.assertTrue(result and result.get("suppressed"), msg=str(result))
                self.assertEqual(result.get("reason"), "weak_ck_code")

    def test_status_suffix_still_suppressed(self):
        # 状态后缀不带空格时现在会整段进入候选串，因此仍能被识别为弱码。
        text = "CKAbCdEf1已使用"
        result = self.match(text)
        self.assertTrue(result and result.get("suppressed"), msg=str(result))
        self.assertEqual(result.get("reason"), "weak_ck_code")

    def test_chinese_sentence_with_glued_digits_is_suppressed(self):
        # 86219：正文是中文问答，压缩空白后 “115ck” 被并进候选串，曾误判为强码。
        text = (
            "登录ck的客户端，没有被再次登录，就不会过期。\n"
            "━━━━━━━━━━━━━━━\n"
            "[问题摘要]: 为什么这个115ck老是掉"
        )
        self.assertTrue(self.live_rule.search(text))
        result = self.match(text)
        self.assertTrue(result and result.get("suppressed"), msg=str(result))
        self.assertEqual(result.get("reason"), "weak_ck_code")

    def test_real_code_with_nearby_digits_is_not_suppressed(self):
        text = "115ck AbCdEf123456 可用"
        result = self.match(text) or {}
        self.assertFalse(result.get("suppressed"), msg=str(result))

    def test_real_ck_code_is_not_suppressed(self):
        text = "CKAbCdEf123456"
        self.assertTrue(self.live_rule.search(text))
        result = self.match(text) or {}
        self.assertFalse(result.get("suppressed"), msg=str(result))


if __name__ == "__main__":
    unittest.main()
