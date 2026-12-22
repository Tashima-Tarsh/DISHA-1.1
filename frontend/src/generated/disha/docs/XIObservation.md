
# XIObservation

A source-reported announced XI; never automatically an official XI.

## Properties

Name | Type
------------ | -------------
`matchId` | string
`sourceUrl` | string
`observedAtUtc` | Date
`teamA` | string
`teamB` | string
`playersA` | Array&lt;string&gt;
`playersB` | Array&lt;string&gt;
`announcementType` | string

## Example

```typescript
import type { XIObservation } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "sourceUrl": null,
  "observedAtUtc": null,
  "teamA": null,
  "teamB": null,
  "playersA": null,
  "playersB": null,
  "announcementType": null,
} satisfies XIObservation

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as XIObservation
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


