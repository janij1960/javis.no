export default class {
  data() { return { pagination: { data: "filer", size: 1, alias: "f" }, filer: ["nyheter", "kategorier"], permalink: (d) => `/data/${d.f}.json`, eleventyExcludeFromCollections: true }; }
  render(d) { return JSON.stringify(d[d.f]); }
}
