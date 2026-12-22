
# BrowserPoolSnapshot


## Properties

Name | Type
------------ | -------------
`matchId` | string
`pageUrl` | string
`observedAtUtc` | Date
`players` | [Array&lt;BrowserPlayer&gt;](BrowserPlayer.md)

## Example

```typescript
import type { BrowserPoolSnapshot } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "pageUrl": null,
  "observedAtUtc": null,
  "players": null,
} satisfies BrowserPoolSnapshot

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as BrowserPoolSnapshot
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


