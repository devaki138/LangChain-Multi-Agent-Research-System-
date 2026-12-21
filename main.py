from src.tools.tool import web_search, scrape_url

results = scrape_url.invoke("https://techcrunch.com/category/artificial-intelligence/")
print(results)
