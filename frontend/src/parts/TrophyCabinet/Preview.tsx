import type { ReactElement } from 'react';

import ErrorAlert from '../../components/Alert/ErrorAlert';
import { PreviewHeader } from '../../components/PreviewHeader/PreviewHeader';
import Spinner from '../../components/Spinner/Spinner';
import { TrophySVGIcons } from '../../components/TrophySVGIcons/TrophySVGIcons';
import type { PreviewProps } from '../../interfaces/PreviewProps';
import useTrophySVGIcons from '../../utils/APIClient/apiClient';

const Preview = (props: PreviewProps): ReactElement => {
  const { url } = props;
  const { trophies, isLoading, isError } = useTrophySVGIcons(url);

  if (isLoading) {
    return (
      <>
        <PreviewHeader />
        <Spinner />
      </>
    );
  }

  if (isError || !trophies) {
    return (
      <>
        <PreviewHeader />
        <ErrorAlert message='Not found user.' />
      </>
    );
  }

  return (
    <>
      <PreviewHeader />
      <TrophySVGIcons trophies={trophies} />
    </>
  );
};

export default Preview;
