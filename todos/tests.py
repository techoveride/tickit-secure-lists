from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from .models import Item, TodoList

PASSWORD = "Sturdy-Pass-2026"


class BaseTodoTest(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", password=PASSWORD)
        self.bob = User.objects.create_user("bob", password=PASSWORD)
        self.client.force_login(self.alice)
        self.list = TodoList.objects.create(owner=self.alice, name="Groceries")
        self.open_item = Item.objects.create(todo_list=self.list, text="Milk")
        self.done_item = Item.objects.create(todo_list=self.list, text="Bread", done=True)


class SignedOutTests(TestCase):
    def test_signed_out_visitor_is_sent_to_login(self):
        alice = User.objects.create_user("alice", password=PASSWORD)
        tl = TodoList.objects.create(owner=alice, name="Secret")
        item = Item.objects.create(todo_list=tl, text="hidden")
        urls = [
            ("get", reverse("todos:index")),
            ("get", reverse("todos:detail", args=[tl.pk])),
            ("get", reverse("todos:delete", args=[tl.pk])),
            ("post", reverse("todos:rename", args=[tl.pk])),
            ("post", reverse("todos:add_item", args=[tl.pk])),
            ("post", reverse("todos:toggle_item", args=[tl.pk, item.pk])),
            ("post", reverse("todos:delete_item", args=[tl.pk, item.pk])),
        ]
        for method, url in urls:
            resp = getattr(self.client, method)(url)
            self.assertEqual(resp.status_code, 302, url)
            self.assertTrue(resp["Location"].startswith(reverse("login")), url)
        item.refresh_from_db()
        self.assertFalse(item.done)


class ListTests(BaseTodoTest):
    def test_create_list(self):
        resp = self.client.post(reverse("todos:index"), {"name": "  Work  "})
        new = TodoList.objects.get(name="Work")
        self.assertEqual(new.owner, self.alice)
        self.assertRedirects(resp, reverse("todos:detail", args=[new.pk]))

    def test_create_list_rejects_blank_name(self):
        resp = self.client.post(reverse("todos:index"), {"name": "   "})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "can&#x27;t be empty")
        self.assertEqual(TodoList.objects.count(), 1)

    def test_create_list_rejects_too_long_name(self):
        self.client.post(reverse("todos:index"), {"name": "x" * 101})
        self.assertEqual(TodoList.objects.count(), 1)

    def test_index_shows_only_own_lists_with_open_count(self):
        TodoList.objects.create(owner=self.bob, name="Bob private plans")
        resp = self.client.get(reverse("todos:index"))
        self.assertContains(resp, "Groceries")
        self.assertContains(resp, "1 open")
        self.assertNotContains(resp, "Bob private plans")

    def test_rename_list(self):
        self.client.post(reverse("todos:rename", args=[self.list.pk]), {"name": "Food"})
        self.list.refresh_from_db()
        self.assertEqual(self.list.name, "Food")

    def test_rename_rejects_blank(self):
        self.client.post(reverse("todos:rename", args=[self.list.pk]), {"name": " "})
        self.list.refresh_from_db()
        self.assertEqual(self.list.name, "Groceries")

    def test_delete_needs_confirmation(self):
        resp = self.client.get(reverse("todos:delete", args=[self.list.pk]))
        self.assertContains(resp, "Yes, delete this list")
        self.assertTrue(TodoList.objects.filter(pk=self.list.pk).exists())
        resp = self.client.post(reverse("todos:delete", args=[self.list.pk]))
        self.assertRedirects(resp, reverse("todos:index"))
        self.assertFalse(TodoList.objects.filter(pk=self.list.pk).exists())
        self.assertFalse(Item.objects.filter(pk=self.open_item.pk).exists())


class ItemTests(BaseTodoTest):
    def test_add_item(self):
        self.client.post(reverse("todos:add_item", args=[self.list.pk]), {"text": " Eggs "})
        self.assertTrue(self.list.items.filter(text="Eggs").exists())

    def test_add_blank_item_rejected(self):
        self.client.post(reverse("todos:add_item", args=[self.list.pk]), {"text": "  "})
        self.assertEqual(self.list.items.count(), 2)

    def test_edit_item(self):
        self.client.post(
            reverse("todos:edit_item", args=[self.list.pk, self.open_item.pk]), {"text": "Oat milk"}
        )
        self.open_item.refresh_from_db()
        self.assertEqual(self.open_item.text, "Oat milk")

    def test_toggle_item_both_ways(self):
        url = reverse("todos:toggle_item", args=[self.list.pk, self.open_item.pk])
        self.client.post(url)
        self.open_item.refresh_from_db()
        self.assertTrue(self.open_item.done)
        self.client.post(url)
        self.open_item.refresh_from_db()
        self.assertFalse(self.open_item.done)

    def test_toggle_requires_post(self):
        url = reverse("todos:toggle_item", args=[self.list.pk, self.open_item.pk])
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_delete_item(self):
        self.client.post(reverse("todos:delete_item", args=[self.list.pk, self.open_item.pk]))
        self.assertFalse(Item.objects.filter(pk=self.open_item.pk).exists())

    def test_done_items_struck_through_and_last(self):
        Item.objects.create(todo_list=self.list, text="Apples")
        resp = self.client.get(reverse("todos:detail", args=[self.list.pk]))
        html = resp.content.decode()
        self.assertIn("<s>Bread</s>", html)
        self.assertIn("is-done", html)
        self.assertLess(html.index("Apples"), html.index("<s>Bread</s>"))
        self.assertLess(html.index("Milk"), html.index("<s>Bread</s>"))
        self.assertContains(resp, "2 open")

    def test_filters_and_clear_completed(self):
        resp = self.client.get(reverse("todos:detail", args=[self.list.pk]) + "?show=open")
        self.assertContains(resp, "Milk")
        self.assertNotContains(resp, "<s>Bread</s>")
        resp = self.client.get(reverse("todos:detail", args=[self.list.pk]) + "?show=done")
        self.assertContains(resp, "<s>Bread</s>")
        self.client.post(reverse("todos:clear_completed", args=[self.list.pk]))
        self.assertEqual(list(self.list.items.values_list("text", flat=True)), ["Milk"])

    def test_item_text_is_html_escaped(self):
        self.client.post(
            reverse("todos:add_item", args=[self.list.pk]), {"text": "<script>alert(1)</script>"}
        )
        resp = self.client.get(reverse("todos:detail", args=[self.list.pk]))
        self.assertNotContains(resp, "<script>alert(1)</script>")
        self.assertContains(resp, "&lt;script&gt;alert(1)&lt;/script&gt;")


class IsolationTests(BaseTodoTest):
    """Bob must never read or change Alice's data, even by editing URLs or requests."""

    def setUp(self):
        super().setUp()
        self.client.force_login(self.bob)

    def test_bob_cannot_view_alices_list(self):
        resp = self.client.get(reverse("todos:detail", args=[self.list.pk]))
        self.assertEqual(resp.status_code, 404)
        self.assertNotContains(resp, "Groceries", status_code=404)

    def test_bob_cannot_rename_or_delete_alices_list(self):
        self.assertEqual(self.client.post(reverse("todos:rename", args=[self.list.pk]), {"name": "pwn"}).status_code, 404)
        self.assertEqual(self.client.get(reverse("todos:delete", args=[self.list.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("todos:delete", args=[self.list.pk])).status_code, 404)
        self.list.refresh_from_db()
        self.assertEqual(self.list.name, "Groceries")

    def test_bob_cannot_touch_alices_items(self):
        for name in ("toggle_item", "delete_item"):
            url = reverse(f"todos:{name}", args=[self.list.pk, self.open_item.pk])
            self.assertEqual(self.client.post(url).status_code, 404)
        url = reverse("todos:edit_item", args=[self.list.pk, self.open_item.pk])
        self.assertEqual(self.client.post(url, {"text": "pwn"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("todos:add_item", args=[self.list.pk]), {"text": "x"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("todos:clear_completed", args=[self.list.pk])).status_code, 404)
        self.open_item.refresh_from_db()
        self.assertEqual((self.open_item.text, self.open_item.done), ("Milk", False))
        self.assertEqual(self.list.items.count(), 2)

    def test_bob_cannot_reach_alices_item_through_his_own_list(self):
        bobs = TodoList.objects.create(owner=self.bob, name="Bob")
        url = reverse("todos:toggle_item", args=[bobs.pk, self.open_item.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
        url = reverse("todos:edit_item", args=[bobs.pk, self.open_item.pk])
        self.assertEqual(self.client.post(url, {"text": "pwn"}).status_code, 404)
        self.open_item.refresh_from_db()
        self.assertEqual((self.open_item.text, self.open_item.done), ("Milk", False))

    def test_extra_owner_field_in_request_is_ignored(self):
        self.client.post(reverse("todos:index"), {"name": "Mine", "owner": self.alice.pk})
        self.assertEqual(TodoList.objects.get(name="Mine").owner, self.bob)


class CsrfTests(BaseTodoTest):
    def test_post_without_csrf_token_is_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.alice)
        resp = client.post(reverse("todos:index"), {"name": "Forged"})
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(TodoList.objects.filter(name="Forged").exists())


class HeadersTests(BaseTodoTest):
    def test_security_headers(self):
        resp = self.client.get(reverse("todos:index"))
        self.assertIn("default-src 'self'", resp["Content-Security-Policy"])
        self.assertEqual(resp["X-Frame-Options"], "DENY")
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertEqual(resp["Cache-Control"], "no-store")

    def test_health_check(self):
        self.client.logout()
        self.assertEqual(self.client.get("/healthz").content, b"ok")


class WelcomeGuideTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("newbie", password=PASSWORD)
        self.client.force_login(self.user)

    def test_new_user_sees_guide_with_no_steps_done(self):
        resp = self.client.get(reverse("todos:index"))
        self.assertContains(resp, "Welcome to Tickit, newbie")
        self.assertEqual([done for _, _, done in resp.context["welcome_steps"]], [False, False, False])

    def test_steps_tick_off_and_guide_goes_after_first_done_item(self):
        tl = TodoList.objects.create(owner=self.user, name="Home")
        item = Item.objects.create(todo_list=tl, text="Sweep")
        resp = self.client.get(reverse("todos:index"))
        self.assertEqual([done for _, _, done in resp.context["welcome_steps"]], [True, True, False])
        item.done = True
        item.save()
        self.assertNotContains(self.client.get(reverse("todos:index")), "Welcome to Tickit")

    def test_hide_guide_and_show_again_with_help_link(self):
        self.assertEqual(self.client.get(reverse("todos:hide_welcome")).status_code, 405)
        self.client.post(reverse("todos:hide_welcome"))
        self.assertNotContains(self.client.get(reverse("todos:index")), "Welcome to Tickit")
        self.assertContains(self.client.get(reverse("todos:index") + "?tips=1"), "Welcome to Tickit")

    def test_other_users_items_do_not_tick_my_steps(self):
        other = User.objects.create_user("other", password=PASSWORD)
        tl = TodoList.objects.create(owner=other, name="Theirs")
        Item.objects.create(todo_list=tl, text="x", done=True)
        resp = self.client.get(reverse("todos:index"))
        self.assertEqual([done for _, _, done in resp.context["welcome_steps"]], [False, False, False])


class ToastTests(BaseTodoTest):
    def test_ticking_an_item_shows_a_done_toast(self):
        url = reverse("todos:toggle_item", args=[self.list.pk, self.open_item.pk])
        resp = self.client.post(url, follow=True)
        self.assertContains(resp, "toast-success")
        self.assertContains(resp, "All done in “Groceries”")

    def test_ticking_one_of_several_and_reopening(self):
        Item.objects.create(todo_list=self.list, text="Eggs")
        url = reverse("todos:toggle_item", args=[self.list.pk, self.open_item.pk])
        self.assertContains(self.client.post(url, follow=True), "Done: “Milk” is ticked off.")
        self.assertContains(self.client.post(url, follow=True), "“Milk” is open again.")

    def test_page_has_no_inline_scripts_or_styles(self):
        html = self.client.get(reverse("todos:detail", args=[self.list.pk])).content.decode()
        self.assertNotIn("<script>", html)
        self.assertNotIn("style=", html)
        self.assertIn("js/theme-init", html)
