"""One list, row 500 (Link Shelf): a profile holds up to three web links, and nothing else."""

def test_up_to_three_web_links(client, riya):
    put = lambda *x: client.patch("/me/profile", headers=riya, json={"links": list(x)})  # noqa: E731
    now = lambda: client.get("/me/profile", headers=riya).json()["links"]  # noqa: E731
    r = put(" https://a.example ", " ", "http://b.example/x"); assert r.status_code == 200, r.text
    assert now() == ["https://a.example", "http://b.example/x"]
    assert put(*[f"https://{x}.example" for x in "abcd"]).status_code == 422
    for bad in ("javascript:alert(1)", "a.example", 'https://a.example/"x'): assert put(bad).status_code == 400, bad
    assert len(now()) == 2 and put().status_code == 200 and now() == []
