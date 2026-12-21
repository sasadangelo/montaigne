# Medium edition: after the site is built, writes a Medium-friendly copy of each
# post with `medium: true` in its front matter to /medium/<slug>/. Medium's
# "Import a story" tool is the only reader of these pages:
#   - code blocks become plain <pre> with <br> line breaks (Rouge's <span>
#     markup is dropped, and Medium ignores newlines);
#   - SVG and WebP images, which Medium does not accept, are converted to PNG
#     (GIF for animated WebP) and served from /medium/img/;
#   - tables, which Medium does not support, become PNG screenshots taken with
#     headless Chrome, always complete even when the table is wider than the
#     blog's column (bullet lists when Chrome is not available);
#   - headings shift to <h3>/<h4>, the two levels Medium uses itself;
#   - internal links become absolute, so they point back to the blog, and are
#     tagged (utm_source=medium, utm_medium=referral, utm_campaign=<slug>) so
#     the readers Medium sends are counted on Medium in Google Analytics.
# The pages carry noindex and are not part of site.pages, so they stay out of
# search results, the feed, and the sitemap. They have no canonical link: Medium's
# importer follows it and takes the images from the original article, which are
# SVG and get dropped. Set the canonical link in the story's settings on Medium.
#
# Image conversion needs rsvg-convert (librsvg), ImageMagick (magick, or
# convert/identify for ImageMagick 6), and Google Chrome or Chromium. Converted images are cached in
# .jekyll-cache/medium-images/ by content hash, so only new or changed images
# are converted. A missing tool only produces a warning: the build never fails.
require "cgi"
require "digest"
require "fileutils"
require "open3"
require "tmpdir"

module MediumEdition
  CODE_BLOCK = %r{<div class="language-[\w-]+ highlighter-rouge"><div class="highlight"><pre class="highlight"><code>(.*?)</code></pre></div></div>}m
  TABLE = %r{<table>(.*?)</table>}m

  module_function

  def strip_tags(html)
    html.gsub(/<[^>]+>/, "")
  end

  def cells(row_html, tag)
    row_html.scan(%r{<#{tag}[^>]*>(.*?)</#{tag}>}m).map { |c| c.first.strip }
  end

  # A table becomes one bullet per row: the first cell in bold, then the other
  # cells, each introduced by its column header.
  def table_to_list(table_html)
    rows = table_html.scan(%r{<tr>(.*?)</tr>}m).map(&:first)
    return table_html if rows.empty?

    headers = cells(rows.first, "th").map { |h| strip_tags(h) }
    body = rows.drop(1).map { |r| cells(r, "td") }.reject(&:empty?)
    items = body.map do |row|
      first = strip_tags(row.first)
      rest = row.drop(1).each_with_index.map do |cell, i|
        header = headers[i + 1].to_s
        # Lower-case the header's first letter, but keep acronyms such as RAG.
        label = header =~ /\A[A-Z][a-z]/ ? header.sub(/\A./, &:downcase) : header
        header.empty? ? cell : "#{label}: #{cell.gsub(%r{</?strong>}, '')}"
      end
      text = rest.each_with_index.reduce("") do |acc, (part, i)|
        next part if i.zero?

        # After a cell that ends a sentence, start the next one with a capital.
        if strip_tags(rest[i - 1]) =~ /[?!.]\z/
          acc + " " + part.sub(/\A./, &:upcase)
        else
          acc + "; " + part
        end
      end
      "<li><strong>#{first}</strong>#{rest.empty? ? '' : ' — ' + text}</li>"
    end
    "<ul>\n#{items.join("\n")}\n</ul>"
  end

  SVG_WIDTH = 1520 # 2x the blog's 760 px column

  def tool(*names)
    names.find { |n| system("command -v #{n} > /dev/null 2>&1") }
  end

  def run(*cmd)
    _out, err, status = Open3.capture3(*cmd)
    Jekyll.logger.warn "Medium edition:", "#{cmd.first} failed: #{err.strip}" unless status.success?
    status.success?
  end

  # Converts src (an SVG or WebP file) into the cache and returns the cached
  # file, or nil when it cannot be converted.
  def convert(site, src)
    cache = File.join(site.source, ".jekyll-cache", "medium-images")
    FileUtils.mkdir_p(cache)
    key = Digest::SHA1.file(src).hexdigest
    existing = Dir[File.join(cache, "#{key}.{png,gif}")].first
    return existing if existing

    if src.end_with?(".svg")
      rsvg = tool("rsvg-convert")
      return warn_missing("rsvg-convert", src) unless rsvg

      dst = File.join(cache, "#{key}.png")
      return dst if run(rsvg, "-w", SVG_WIDTH.to_s, src, "-o", dst)
    else
      magick = tool("magick")
      identify = magick ? [magick, "identify"] : [tool("identify")].compact
      convert = magick ? [magick] : [tool("convert")].compact
      return warn_missing("ImageMagick", src) if identify.empty? || convert.empty?

      frames, = Open3.capture2(*identify, src)
      if frames.lines.size > 1
        dst = File.join(cache, "#{key}.gif")
        return dst if run(*convert, src, "-coalesce", "-layers", "optimize", dst)
      else
        dst = File.join(cache, "#{key}.png")
        return dst if run(*convert, src, dst)
      end
    end
    FileUtils.rm_f(dst)
    nil
  end

  def warn_missing(name, src)
    Jekyll.logger.warn "Medium edition:", "#{name} not found, #{src} left as is"
    nil
  end

  # For an /assets/img/... SVG or WebP, copies a PNG or GIF version to
  # /medium/img/ and returns its path; returns nil for any other image.
  def medium_image(site, src)
    path = src.sub(%r{\A#{Regexp.escape(site.config['url'].to_s)}}, "").sub(%r{\A#{Regexp.escape(site.baseurl.to_s)}}, "")
    return nil unless path =~ %r{\A/assets/img/(.+)\.(svg|webp)\z}

    base = Regexp.last_match(1)
    file = File.join(site.source, path)
    return nil unless File.file?(file)

    cached = convert(site, file)
    return nil unless cached

    target = "/medium/img/#{base}#{File.extname(cached)}"
    FileUtils.mkdir_p(File.dirname(File.join(site.dest, target)))
    FileUtils.cp(cached, File.join(site.dest, target))
    target
  end

  # The blog's table style (_sass/main.scss), in a 760 px column. A table's
  # width works as a minimum: one that cannot wrap into 760 px grows instead,
  # as it would scroll on the blog, and the screenshot keeps all of it.
  TABLE_PAGE = <<~HTML
    <!DOCTYPE html>
    <html><head><meta charset="utf-8"><style>
    html, body { margin: 0; background: #ffffff; }
    body { padding: 24px; font-family: Georgia, 'Times New Roman', serif; font-size: 16.5px; color: #3d3d3d; }
    table { border-collapse: collapse; width: 760px; }
    th, td { border: 1px solid #d0d7de; padding: 8px 12px; text-align: left; vertical-align: top; line-height: 1.45; }
    th { background-color: #f0f4ff; font-weight: 700; color: #1a3d6e; }
    tr:nth-child(even) { background-color: #f7f9fc; }
    a { color: #2a5a9a; text-decoration: none; }
    code { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 0.88em; background: #f3f4f6; padding: 1px 4px; border-radius: 3px; }
    </style></head><body>%s</body></html>
  HTML
  TABLE_WINDOW_WIDTH = 2400 # CSS px, far wider than any table

  def chrome
    candidates = [ENV["CHROME"], "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].compact
    candidates.find { |c| c.include?("/") ? File.executable?(c) : tool(c) }
  end

  # Takes a screenshot of the table at 2x, trims the white around it, and keeps
  # a 24 px margin. The window grows until the table no longer touches its
  # bottom edge, so long tables are never cut.
  def render_table(site, table_html)
    cache = File.join(site.source, ".jekyll-cache", "medium-images")
    FileUtils.mkdir_p(cache)
    page = format(TABLE_PAGE, table_html)
    dst = File.join(cache, "table-#{Digest::SHA1.hexdigest(page)}.png")
    return dst if File.exist?(dst)

    browser = chrome
    magick = tool("magick")
    convert = magick ? [magick] : [tool("convert")].compact
    return warn_missing("Chrome", "a table") unless browser
    return warn_missing("ImageMagick", "a table") if convert.empty?

    Dir.mktmpdir do |tmp|
      html = File.join(tmp, "table.html")
      shot = File.join(tmp, "shot.png")
      File.write(html, page)
      height = 1200
      loop do
        ok = run(browser, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                 "--force-device-scale-factor=2", "--window-size=#{TABLE_WINDOW_WIDTH},#{height}",
                 "--screenshot=#{shot}", "file://#{html}")
        return nil unless ok && File.exist?(shot)

        box, = Open3.capture2(*convert, shot, "-format", "%@", "info:")
        _w, h, _x, y = box.scan(/\d+/).map(&:to_i)
        break if y + h < height * 2 - 4 || height >= 12_000

        height *= 2
      end
      run(*convert, shot, "-trim", "+repage", "-bordercolor", "white", "-border", "48", dst)
    end
    File.exist?(dst) ? dst : nil
  end

  def table_image(site, slug, index, table_html)
    cached = render_table(site, table_html)
    return nil unless cached

    target = "/medium/img/#{slug}-table-#{index}.png"
    FileUtils.mkdir_p(File.join(site.dest, "medium", "img"))
    FileUtils.cp(cached, File.join(site.dest, target))
    target
  end

  def transform(site, html, slug)
    url = site.config["url"].to_s + site.baseurl.to_s
    # Medium's importer drops the newlines in a <pre>: break the lines with <br>,
    # as Medium's own markup does.
    html = html.gsub(CODE_BLOCK) { "<pre>#{strip_tags(Regexp.last_match(1)).chomp.gsub("\n", '<br>')}</pre>" }
    index = 0
    html = html.gsub(TABLE) do
      inner = Regexp.last_match(1)
      index += 1
      image = table_image(site, slug, index, "<table>#{inner}</table>")
      if image
        headers = cells(inner[%r{<tr>(.*?)</tr>}m, 1].to_s, "th").map { |h| strip_tags(h) }
        alt = CGI.escapeHTML("Table: #{headers.join(', ')}")
        %(<figure><img src="#{url}#{image}" alt="#{alt}"></figure>)
      else
        table_to_list(inner)
      end
    end
    html = html.gsub(/<img([^>]*?)src="([^"]+)"/) do
      attrs, src = Regexp.last_match(1), Regexp.last_match(2)
      replacement = medium_image(site, src)
      %(<img#{attrs}src="#{replacement ? url + replacement : src}")
    end
    html = html.gsub(/(href|src)="\/(?!\/)/) { %(#{Regexp.last_match(1)}="#{url}/) }
    html = html.gsub(/href="(#{Regexp.escape(url)}\/[^"]*)"/) { %(href="#{tagged(Regexp.last_match(1), slug)}") }
    # Medium has two heading levels, which its own markup writes as <h3> and
    # <h4>: shift the blog's <h2>/<h3> (and below) to them and drop the ids.
    html = html.gsub(%r{<(/?)h([2-6])(?:\s[^>]*)?>}) do
      level = [Regexp.last_match(2).to_i + 1, 4].min
      "<#{Regexp.last_match(1)}h#{level}>"
    end
    # Medium imports images most reliably as <figure><img><figcaption>, the
    # markup it uses itself: keep only src and alt, and turn the <em> line that
    # follows an image into its caption.
    html.gsub(%r{<p>(<img[^>]*>)\s*(?:<em>(.*?)</em>)?</p>}m) do
      img, caption = Regexp.last_match(1), Regexp.last_match(2)
      src = img[/src="([^"]*)"/, 1]
      alt = img[/alt="([^"]*)"/, 1].to_s
      figcaption = caption ? "<figcaption>#{caption}</figcaption>" : ""
      %(<figure><img src="#{src}" alt="#{alt}">#{figcaption}</figure>)
    end
  end

  # A link to the blog with the Medium tags, before its #anchor, keeping its own query.
  def tagged(link, slug)
    return link if link.include?("utm_source=")

    base, anchor = link.split("#", 2)
    tags = "utm_source=medium&amp;utm_medium=referral&amp;utm_campaign=#{CGI.escape(slug)}"
    joined = base.include?("?") ? "#{base}&amp;#{tags}" : "#{base}?#{tags}"
    anchor ? "#{joined}##{anchor}" : joined
  end

  def page(site, post, body)
    title = CGI.escapeHTML(post.data["title"].to_s)
    <<~HTML
      <!DOCTYPE html>
      <html lang="en">
      <head>
      <meta charset="utf-8">
      <meta name="robots" content="noindex, nofollow">
      <title>#{title}</title>
      </head>
      <body>
      <article>
      <h1>#{title}</h1>
      #{body}
      </article>
      </body>
      </html>
    HTML
  end
end

Jekyll::Hooks.register :site, :post_write do |site|
  posts = site.posts.docs.select { |post| post.data["medium"] }
  posts.each do |post|
    slug = post.data["slug"] || File.basename(post.url)
    dir = File.join(site.dest, "medium", slug)
    FileUtils.mkdir_p(dir)
    body = MediumEdition.transform(site, post.content, slug)
    File.write(File.join(dir, "index.html"), MediumEdition.page(site, post, body))
  end
  Jekyll.logger.info "Medium edition:", "#{posts.size} posts in /medium/"
end
