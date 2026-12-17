# Social image: X, Substack, LinkedIn and Facebook do not show SVG images in
# link previews, and Google ignores them in structured data. For each post whose
# front matter `image:` is an SVG under /assets/img/, this plugin renders a PNG
# copy (1520 px wide, 2x the blog's column) to /assets/img/social/ and uses it
# while the post itself is rendered, so jekyll-seo-tag's og:image and
# twitter:image and the JSON-LD image point to the PNG. Everywhere else, such as
# the post listings, `image` keeps its SVG.
#
# The conversion is MediumEdition.convert (rsvg-convert, cached by content hash
# in .jekyll-cache/medium-images/). Heroes with rounded corners leave them
# transparent, which some apps show as black or white triangles: ImageMagick
# fills them with the colour at the top edge. Without rsvg-convert the build
# only warns and the previews keep the SVG; without ImageMagick the corners
# stay transparent.
require "fileutils"
require "open3"
require_relative "medium_edition"

module SocialImage
  SVG_IMAGE = %r{\A/assets/img/(.+)\.svg\z}
  TARGET_DIR = "/assets/img/social"

  module_function

  # Returns a copy of png with its transparent pixels filled with the colour
  # at the middle of its top edge, or png itself when it has no transparency.
  def opaque(png)
    magick = MediumEdition.tool("magick")
    convert = magick ? [magick] : [MediumEdition.tool("convert")].compact
    return png if convert.empty?

    info, = Open3.capture2(*convert, png, "-format", "%[opaque] %[pixel:p{%[fx:w/2],4}]", "info:")
    is_opaque, colour = info.split(" ", 2)
    return png if is_opaque == "True" || colour.to_s.empty?

    dst = png.sub(/\.png\z/, "-opaque.png")
    return dst if File.exist?(dst)

    MediumEdition.run(*convert, png, "-background", colour.sub(/srgba\((.*),[\d.]+\)/, 'srgb(\\1)'),
                      "-alpha", "remove", "-alpha", "off", dst) ? dst : png
  end

  # Converts the post's SVG image and records the PNG to use for previews.
  def prepare(site, post)
    image = post.data["image"]
    return unless image.is_a?(String) && image =~ SVG_IMAGE

    source = File.join(site.source, image)
    return unless File.file?(source)

    cached = MediumEdition.convert(site, source)
    return unless cached

    post.data["social_image"] = "#{TARGET_DIR}/#{File.basename(Regexp.last_match(1))}.png"
    post.data["social_image_cached"] = opaque(cached)
  end
end

Jekyll::Hooks.register :site, :post_read do |site|
  site.posts.docs.each { |post| SocialImage.prepare(site, post) }
end

# Swap the image only while the post's own page is rendered.
Jekyll::Hooks.register :posts, :pre_render do |post, _payload|
  next unless post.data["social_image"]

  post.data["svg_image"] = post.data["image"]
  post.data["image"] = post.data["social_image"]
end

Jekyll::Hooks.register :posts, :post_render do |post|
  post.data["image"] = post.data.delete("svg_image") if post.data["svg_image"]
end

Jekyll::Hooks.register :site, :post_write do |site|
  posts = site.posts.docs.select { |post| post.data["social_image_cached"] }
  posts.each do |post|
    target = File.join(site.dest, post.data["social_image"])
    FileUtils.mkdir_p(File.dirname(target))
    FileUtils.cp(post.data["social_image_cached"], target)
  end
  Jekyll.logger.info "Social image:", "#{posts.size} PNG previews in #{SocialImage::TARGET_DIR}/"
end
