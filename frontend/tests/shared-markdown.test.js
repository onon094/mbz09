import { test } from 'node:test'
import assert from 'node:assert/strict'
import { renderMarkdown } from '../src/utils/markdown.js'

test('renders Markdown and highlighted code, escapes active HTML', () => {
  assert.ok(renderMarkdown('**hello**').includes('<strong>hello</strong>'))
  assert.match(renderMarkdown('```python\nprint(1)\n```'), /hljs/)
  assert.doesNotMatch(renderMarkdown('<script>alert(1)</script>'), /<script>/)
  assert.doesNotMatch(renderMarkdown('[x](javascript:alert(1))'), /href="javascript:/)
})
