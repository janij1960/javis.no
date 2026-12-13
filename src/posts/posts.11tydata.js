export default {
  layout: "innlegg.njk",
  permalink: (data) => (data.draft ? false : `/${data.page.fileSlug}/`),
};
