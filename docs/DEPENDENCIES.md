# Distribution and dependencies

The repository uses the [MIT license](../LICENSE) for original project code. Retain its copyright and permission notice. Third-party code keeps its own terms. The review covers the source checkout and its checked-in frontend bundle.

## Frontend

The dependency lock and installed licenses were checked against [THIRD_PARTY_NOTICES.txt](../THIRD_PARTY_NOTICES.txt). Preserve the notices for React, React Flow, D3, Lucide including the Feather attribution, Zustand, supporting libraries and Tailwind CSS. The shipped frontend uses permissive MIT, ISC and BSD terms. The build toolchain also contains separately licensed components such as Lightning CSS and caniuse-lite. Do not distribute node_modules as part of the release.

## Python

The pinned Python packages are installed by pip. The source release excludes virtual environments, wheels and vendored copies. The installed metadata includes MIT, BSD, PSF, Apache and MPL licenses. For example, certifi is MPL-2.0 and opentelemetry-api is Apache-2.0. Check license texts, notices and any required corresponding source before distributing dependencies inside an installer or offline package. Recheck this inventory when pins change.

## Artwork and records

On 31 December 2026 the owner confirmed ownership of Antique Gold Arch with Silver Calligraphy and authorized redistribution of the artwork, favicon and screenshot derivatives under the project MIT license. Keep the copyright and permission notice with copies. The screenshots show fictional cases. The repository license does not grant rights to an investigator's evidence.

References include the [MIT text](https://opensource.org/license/mit), [Mozilla MPL FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/) and [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0).
