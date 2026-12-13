export default {
  layout: "side.njk",
  permalink: (data) => (data.draft ? false : `/${data.page.fileSlug}/`),
};
